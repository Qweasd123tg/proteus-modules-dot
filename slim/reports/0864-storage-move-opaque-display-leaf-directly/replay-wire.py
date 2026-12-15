"""Differential: pinned history, cold writer, and retention under real storage workers."""
import base64, hashlib, json, re, select, sqlite3, subprocess, sys, tempfile, uuid
from pathlib import Path
def uid(key):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'arch180-'+str(key)))
def message(i):
    part=dict(part_id=uid('p'+str(i)),provenance='model',scope='conversation',
        payload={'Opaque':{'format':'openai.responses.compaction.v1','data':{
          'type':'compaction','encrypted_content':'a'*4097,'other':{'nested':['first',3]}}}})
    if i%2==0:
        part['payload']={'Opaque':{'format':'anthropic.messages.redacted_thinking','data':{
          'type':'redacted_thinking','data':'b'*4096,'other':{'nested':['second',4]}}}}
    return dict(id=uid('m'+str(i)),role='Assistant',phase=None,parts=[part],
                name=None,tool_call_id=None,metadata=None)
def append(lease,i):
    return dict(lease=lease,operation_id=uid('r'+str(i)),expected=dict(session_seq=i-1,history_revision=i-1),timestamp_ms=1000+i,attribution=dict(execution_id=None,thread_id=uid('thread'),turn_id=None),entry=dict(kind='history_mutated',payload=dict(previous_revision=i-1,new_revision=i,mutation='append',messages=[message(i)],compaction=None,tool_results=[])))
class Worker:
    def __init__(self,source,trace,backend):
        self.child=subprocess.Popen([str(source)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.trace,self.seq,self.backend=trace,0,backend
    def __enter__(self):
        self.call()
        return self
    def __exit__(self,*exc):
        self.child.stdin.close()
        try: assert self.child.wait(timeout=10)==0
        finally:
            if self.child.poll() is None: self.child.kill(); self.child.wait()
    def call(self,operation=None,*,error=None,**args):
        id=f'h:1:{self.seq}'
        self.seq+=1
        ex=dict(slot='session_storage',module_id=self.backend)
        if operation is None:
            method='initialize'
            params=dict(protocol_version='proteus.component/v1',component_id='storage-test',exports=[dict(**ex,contract_version='v1',composition='select_one',module_config={},host_features=["display_projection","display_tail","delete_closed","attachment_retention"])])
        else:
            method='execute'
            params=dict(export=ex,lineage=dict(root_invocation_id=id,parent_invocation_id=None,depth=0),params=dict(operation=operation,**args))
        self.child.stdin.write(json.dumps(dict(jsonrpc='2.0',id=id,method=method,params=params)).encode()+b'\n')
        self.child.stdin.flush()
        assert select.select([self.child.stdout],[],[],10)[0]
        raw=self.child.stdout.readline()
        response=json.loads(raw)
        assert response['id']==id
        if error is not None:
            assert 'error' in response and error in str(response['error']),response
            self.trace.append((operation,response['error']))
            return
        assert 'result' in response and 'error' not in response,response
        result=response['result']
        self.trace.append((operation,result))
        return result


PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/aO0AAAAASUVORK5CYII='

def run(exe, backend, workspace):
    trace = []
    labels = {}
    def label(token, name):
        assert uuid.UUID(token).version == 4
        labels.setdefault(token, name)
    def normalize(obj):
        if isinstance(obj, dict):
            return {k: ('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else normalize(v))
                    for k,v in obj.items()}
        if isinstance(obj, (tuple,list)):
            return [normalize(item) for item in obj]
        if isinstance(obj, str):
            for raw, name in labels.items():
                obj = obj.replace(raw, name)
        return obj
    def record_digest(rows):
        return hashlib.sha256(b''.join(rows)).hexdigest()

    with tempfile.TemporaryDirectory(prefix='arch180-replay.') as tmp:
        config = Path(tmp) / 'cfg'
        config.mkdir()
        labels.update({str(workspace):'<workspace>',tmp:'<root>',Path(tmp).name:'<parent>'})
        wanted = []
        def put(w, i, lease):
            rec = w.call('commit',commit=append(lease,i))['ack']['record']
            assert rec['session_seq'] == i and rec['entry']['payload']['messages'] == [message(i)]
            wanted.append(rec)
        image = dict(sha256=hashlib.sha256(base64.b64decode(PNG)).hexdigest(),
                     bytes=len(base64.b64decode(PNG)))
        with Worker(exe,trace,backend) as w:
            desc = w.call('create',config_root=str(config),workspace_path=str(workspace),
                          session_id=uid('session-'+backend), parent_session_id=None)['descriptor']
            session = desc['session']
            directory = Path(desc['local_path'])
            lease = w.call('acquire_writer',session=session)['lease']
            label(lease['generation'],'<generation>'); label(lease['token'],'<writer1>')
            uploaded = w.call('put_blob',lease=lease,operation_id=uid('png'),
                              data_base64=PNG,expected=image)
            assert uploaded['blob'] == image
            for match in re.findall('[0-9a-f-]{36}',uploaded['local_path']):
                try: value=uuid.UUID(match)
                except ValueError: continue
                if value.version==4: label(match,f'<slot:{len(labels)}>')
            for i in (1,2,3):
                put(w,i,lease)
            w.call('release_writer',lease=lease)

        def physical():
            if backend=='jsonl':
                return (directory/'journal.jsonl').read_bytes().splitlines(keepends=True)
            if backend=='sqlite':
                return sqlite_rows(directory/'journal.sqlite')
            return []
        before = physical()
        assert len(before)==(0 if backend=='conversation' else 3)
        (directory/'.storage-catalog-v1.json').unlink(missing_ok=True)
        if backend=='sqlite':
            # Only the disposable index on our fixture changes. The sealed
            # canonical row bodies are checked unchanged before any new writes.
            with sqlite3.connect(directory/'journal.sqlite') as db:
                assert db.execute('select count(*) from storage_head').fetchone()==(1,)
                db.execute('delete from storage_head')
            assert physical()==before

        with Worker(exe,trace,backend) as w:
            opened = w.call('open',path=str(directory))['descriptor']
            assert opened['session']==session
            if backend=='conversation':
                for match in re.findall('[0-9a-f-]{36}',opened['record_location']):
                    try: value=uuid.UUID(match)
                    except ValueError: continue
                    if value.version==4: label(match,f'<slot:{len(labels)}>')
            prefix = w.call('open_snapshot',session=session)['snapshot']
            label(prefix['snapshot_id'],'<prefix>')
            if before:
                assert prefix['content_sha256']==record_digest(before)
            assert prefix['revision']==dict(session_seq=3,history_revision=3)
            page = w.call('read_records',snapshot=prefix,after_seq=0,limit=10)['page']
            assert page['records']==wanted and page['next_after_seq'] is None
            acquired = w.call('acquire_writer',session=session)
            lease = acquired['lease']
            assert acquired['revision']==prefix['revision']
            label(lease['token'],'<writer2>')
            revived = w.call('resume',lease=lease)['state']
            assert revived['conversation']['messages']==[message(i) for i in (1,2,3)]
            put(w,4,lease)
            current = w.call('open_snapshot',session=session)['snapshot']
            label(current['snapshot_id'],'<current>')
            assert current['revision']==dict(session_seq=4,history_revision=4)
            assert w.call('compare_snapshots',snapshot=current,prefix=prefix)['matches'] is True
            assert w.call('compare_snapshots',snapshot=prefix,prefix=current)['matches'] is False
            latest = w.call('read_records',snapshot=current,after_seq=1,limit=10)['page']
            assert latest['records']==wanted[1:] and latest['next_after_seq'] is None
            w.call('release_snapshot',snapshot=current)
            w.call('release_snapshot',snapshot=prefix)
            w.call('read_records',snapshot=prefix,after_seq=0,limit=10,error='expired or unknown')
            w.call('release_writer',lease=lease)
            retention = w.call('inspect_attachment_retention',session=session)['report']
            assert retention['state']=='inspected' and retention['revision']==current['revision']
            assert retention['owner']==('conversation' if backend=='conversation' else 'session')
            assert len(retention['images'])==1 and retention['images'][0]['image']==image
            assert 'upload_receipt' in retention['images'][0]['roots']
            assert w.call('read_blob',session=session,blob=image)['data_base64']==PNG

        after = physical()
        if before:
            assert len(after)==4 and after[:3]==before
            assert record_digest(after)==current['content_sha256']
        trace.append(('canonical_before_after',[[hashlib.sha256(row).hexdigest() for row in rows]
                                                for rows in (before,after)]))
        return normalize(trace)

def sqlite_rows(file):
    with sqlite3.connect('file:'+str(file)+'?mode=ro',uri=True) as db:
        return [body for body, in db.execute('select payload from journal order by sequence')]

variant, backend, program, workspace = sys.argv[1:]
result = run(Path(program).resolve(strict=True),backend,Path(workspace).resolve(strict=True))
encoded = json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
print('backend',backend,'variant',variant,'replies',len(result)-1,
      'refusals',sum(isinstance(msg,dict) and 'code' in msg and 'message' in msg for _,msg in result),
      'sha256',hashlib.sha256(encoded).hexdigest())
print(encoded.decode())
