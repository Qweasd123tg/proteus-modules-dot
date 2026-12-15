"""Differential: catalog audit, resident reuse, restart, and warm snapshots."""
import hashlib, json, re, select, sqlite3, subprocess, sys, tempfile, uuid
from pathlib import Path
def uid(key):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'arch179-'+str(key)))
def message(i):
    role,source = [('Assistant','model'),('User','user')][i%2]
    return dict(id=uid('m'+str(i)),role=role,phase=None,parts=[dict(part_id=uid('p'+str(i)),provenance=source,scope='conversation',payload={'Text':{'text':f'{i} привет ✓\n'+('abc'*i)}})],name=None,tool_call_id=None,metadata=None)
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


def run(exe, backend, workspace):
    trace, labels = [], {}
    def label(token, name):
        assert uuid.UUID(token).version == 4
        labels.setdefault(token, name)
    def capture_path_labels(path):
        for token in re.findall('[0-9a-f-]{36}',path or ''):
            try:
                candidate = uuid.UUID(token)
            except ValueError:
                continue
            if candidate.version==4:
                label(token, f'<slot:{len(labels)}>')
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

    def digest(rows):
        return hashlib.sha256(b''.join(rows)).hexdigest()

    with tempfile.TemporaryDirectory(prefix='arch179-catalog.') as tmp:
        config = Path(tmp) / 'cfg'
        config.mkdir()
        labels.update({str(workspace):'<workspace>',tmp:'<root>',Path(tmp).name:'<parent>'})
        rows = []
        def add(w,i,lease):
            ack=w.call('commit',commit=append(lease,i))['ack']
            assert ack['revision']==dict(session_seq=i,history_revision=i)
            rows.append(ack['record'])

        def listing(w,audit):
            listed=w.call('list', config_root=str(config),workspace_path=str(workspace),audit=audit)['sessions']
            assert len(listed)==1 and listed[0]['descriptor']['session']==session
            assert listed[0]['message_count']==len(rows)
            capture_path_labels(listed[0]['descriptor']['record_location'])
            return listed[0]

        def snapshot(w, name):
            snap = w.call('open_snapshot',session=session)['snapshot']
            label(snap['snapshot_id'],name)
            assert snap['revision']==dict(session_seq=len(rows),history_revision=len(rows))
            raw=physical()
            if raw:
                assert snap['content_sha256']==digest(raw)
            result = w.call('read_records',snapshot=snap,after_seq=0,limit=10)['page']
            assert result['records']==rows and result['next_after_seq'] is None
            return snap

        def physical():
            if backend=='jsonl':
                return (directory/'journal.jsonl').read_bytes().splitlines(keepends=True)
            if backend=='sqlite':
                with sqlite3.connect('file:'+str(directory/'journal.sqlite')+'?mode=ro',uri=True) as db:
                    return [body for body, in db.execute('select payload from journal order by sequence')]
            return []

        def catalog_index():
            # Compare same-file bytes and identity within each process run;
            # metadata and filesystem stamps differ across independent fixtures.
            st=index.stat()
            envelope=json.loads(index.read_bytes())
            payload=envelope['data']
            assert payload['summary']['descriptor']['session']==session
            assert payload['revision']==dict(session_seq=len(rows),history_revision=len(rows))
            assert payload['fingerprint']==digest(physical())
            return (index.read_bytes(),st.st_ino,st.st_mtime_ns)

        with Worker(exe,trace,backend) as w:
            desc=w.call('create',config_root=str(config),workspace_path=str(workspace),
                        session_id=uid('session-'+backend),parent_session_id=None)['descriptor']
            session=desc['session']
            directory=Path(desc['local_path'])
            index=directory/'.storage-catalog-v1.json'
            acquired=w.call('acquire_writer',session=session)
            lease=acquired['lease']
            label(lease['generation'],'<generation>')
            label(lease['token'],'<writer1>')
            for i in (1,2,3):
                add(w,i,lease)
            w.call('release_writer',lease=lease)
            audit_head=listing(w,True)
            assert not index.exists()
            audited=snapshot(w,'<audit-prefix>')
            w.call('release_snapshot',snapshot=audited)
            assert not index.exists()
            ordinary_head=listing(w,False)
            assert normalize(ordinary_head)==normalize(audit_head)
            durable=catalog_index() if backend!='conversation' else None
            assert normalize(listing(w,False))==normalize(ordinary_head)
            if durable:
                assert catalog_index()==durable
            warm=snapshot(w,'<resident>')
            w.call('release_snapshot',snapshot=warm)
            if durable:
                assert catalog_index()==durable
        before=physical()
        assert len(before)==(0 if backend=='conversation' else 3)

        with Worker(exe,trace,backend) as w:
            cold=listing(w,False)
            assert normalize(cold)==normalize(ordinary_head)
            if durable:
                assert catalog_index()==durable
            prefix=snapshot(w,'<after-restart>')
            assert prefix['content_sha256']==audited['content_sha256']
            acquired=w.call('acquire_writer',session=session)
            lease=acquired['lease']
            label(lease['token'],'<writer2>')
            assert acquired['revision']==prefix['revision']
            resumed=w.call('resume',lease=lease)['state']
            assert resumed['conversation']['messages']==[message(i) for i in (1,2,3)]
            add(w,4,lease)
            assert listing(w,True)['message_count']==4
            updated=snapshot(w,'<new-prefix>')
            assert w.call('compare_snapshots',snapshot=updated,prefix=prefix)['matches'] is True
            assert w.call('compare_snapshots',snapshot=prefix,prefix=updated)['matches'] is False
            assert listing(w,False)['message_count']==4
            w.call('release_snapshot',snapshot=updated)
            w.call('release_snapshot',snapshot=prefix)
            w.call('read_records',snapshot=prefix,after_seq=0,limit=10,error='expired or unknown')
            w.call('release_writer',lease=lease)

        after=physical()
        if before:
            assert len(after)==4 and after[:3]==before
            assert digest(after)==updated['content_sha256']
            catalog_index()
        trace.append(('canonical_before_after',[[hashlib.sha256(row).hexdigest() for row in seq]
                                                for seq in (before,after)]))
        return normalize(trace)

variant, backend, program, workspace = sys.argv[1:]
result = run(Path(program).resolve(strict=True),backend,Path(workspace).resolve(strict=True))
encoded = json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
print('backend',backend,'variant',variant,'replies',len(result)-1,
      'refusals',sum(isinstance(msg,dict) and 'code' in msg and 'message' in msg for _,msg in result),
      'sha256',hashlib.sha256(encoded).hexdigest())
print(encoded.decode())
