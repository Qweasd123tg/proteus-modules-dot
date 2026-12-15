"""Compare actual Conversation and physical JSONL process entry points."""
import collections, json, subprocess, uuid, tempfile, select, hashlib, itertools, copy
from pathlib import Path
def uid(key):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'arch174-'+str(key)))
def message(i):
    role,source = [('Assistant','model'),('User','user')][i%2]
    return dict(id=uid('m'+str(i)),role=role,phase=None,parts=[dict(part_id=uid('p'+str(i)),provenance=source,scope='conversation',payload={'Text':{'text':f'{i} привет ✓\n'+('abc'*i)}})],name=None,tool_call_id=None,metadata=None)
def append(lease,i):
    return dict(lease=lease,operation_id=uid('r'+str(i)),expected=dict(session_seq=i-1,history_revision=i-1),timestamp_ms=1000+i,attribution=dict(execution_id=None,thread_id=uid('thread'),turn_id=None),entry=dict(kind='history_mutated',payload=dict(previous_revision=i-1,new_revision=i,mutation='append',messages=[message(i)],compaction=None,tool_results=[])))
class Worker:
    def __init__(self,source,trace,backend):
        self.child=subprocess.Popen([('./worker-' if backend=='jsonl' else './conversation-')+source],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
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

import sys
import base64,re

def run(writer,reader,backend):
    trace=[]; names={}
    def dynamic_path(path):
        # Conversation slot UUIDs are generated during durable genesis and
        # only occur in the returned physical database path. Preserve shape.
        if not path or backend!='conversation':return
        for unexpected in re.findall(r'(?i)(?<![0-9a-f])[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![0-9a-f])',path):
            if unexpected not in names:
                assert uuid.UUID(unexpected).version==4
                names[unexpected]=f'<slot:{len(names)}>'
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(tuple,list)):return [norm(v) for v in x]
        if isinstance(x,str):
            for raw,label in names.items(): x=x.replace(raw,label)
        return x
    body=b'ordinary attachment file fixture'
    sha=hashlib.sha256(body).hexdigest()
    assert sha.upper()!=sha
    blob=dict(sha256=sha,bytes=len(body))
    data=base64.b64encode(body).decode()
    with tempfile.TemporaryDirectory(prefix='arch174-shape.') as tmp:
        root=Path(tmp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        names[tmp]='<root>';names[root.name]='<root-name>'
        with Worker(writer,trace,backend) as w:
            d=w.call('create',config_root=str(cfg),workspace_path=str(ws),
                     session_id=uid('session-'+backend),parent_session_id=None)['descriptor']
            s=d['session']
            lease=w.call('acquire_writer',session=s)['lease']
            for field in ['generation','token']:
                assert uuid.UUID(lease[field]).version==4
                names[lease[field]]='<'+field+'>'
            put=w.call('put_blob',lease=lease,operation_id=uid('upload'),data_base64=data,expected=blob)
            assert put['blob']==blob and Path(put['local_path']).read_bytes()==body
            assert w.call('put_blob',lease=lease,operation_id=uid('upload'),data_base64=data,expected=blob)==put
            got=w.call('read_blob',session=s,blob=blob)
            assert got['blob']==blob and got['data_base64']==data
            w.call('put_blob',lease=lease,operation_id=uid('invalid uppercase'),data_base64=data,
                   expected=dict(blob,sha256=sha.upper()),error='invalid blob hash')
            c=append(lease,1)
            messages=[message(i) for i in range(1,35)]
            c['entry']['payload']['messages']=messages
            ack=w.call('commit',commit=c)['ack']
            assert ack['record']['entry']['payload']['messages']==messages
            w.call('release_writer',lease=lease)
        root_path=Path(d['local_path'])
        blob_path=Path(put['local_path'])
        journal=root_path/'journal.jsonl'
        if backend=='jsonl':
            files=sorted((root_path/'blobs'/'shared').glob('*.bin'))
            assert len(files)==3,'34 messages must use three shared predecessor nodes'
            files=[journal]+files
        else:
            assert not journal.exists()
            files=[]
        files.append(blob_path)
        def persisted():
            return [(norm(str(p)),hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
        seen=persisted()
        with Worker(reader,trace,backend) as w:
            loaded=w.call('open',path=str(root_path))['descriptor']
            assert loaded['session']==s
            dynamic_path(loaded.get('record_location'))
            view=w.call('open_snapshot',session=s)['snapshot']
            assert uuid.UUID(view['snapshot_id']).version==4
            names[view['snapshot_id']]='<snapshot>'
            page=w.call('read_records',snapshot=view,after_seq=0,limit=1)['page']
            assert page['records']==[ack['record']] and page['next_after_seq'] is None
            assert w.call('commit_status',session=s,operation_id=c['operation_id'])['ack']==ack
            assert w.call('read_blob_by_hash',session=s,sha256=sha,max_bytes=len(body))==got
            for bad,error in [(sha.upper(),'invalid blob hash'),
                    *((val,'invalid storage blob digest') for val in [sha[:-1],sha+'0','é'*32])]:
                w.call('read_blob_by_hash',session=s,sha256=bad,max_bytes=len(body),error=error)
            w.call('release_snapshot',snapshot=view)
            report=w.call('inspect_attachment_retention',session=s)['report']
            assert any(item['image']==blob and 'upload_receipt' in item['roots'] for item in report['images'])
            w.call('read_records',snapshot=view,after_seq=0,limit=1,error='expired or unknown')
        assert seen==persisted()
        trace.append(('file-digests',seen))
        return norm(trace)

a,b=sys.argv[1:]
digest=hashlib.sha256()
for backend in ['jsonl','conversation']:
    expected=None
    for writer,reader in itertools.product([a,b],repeat=2):
        result=run(writer,reader,backend)
        if expected is None:
            expected=result
            digest.update(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
        if result!=expected:
            for i,(x,y) in enumerate(zip(result,expected)):
                if x!=y:print('difference',i,str(x)[:2000],str(y)[:2000])
            raise AssertionError('shape or wire changed')
        refusals=sum(isinstance(msg,dict) and 'code' in msg and 'message' in msg for _,msg in result)
        print('backend',backend,'workers',writer,reader,'replies',len(result)-1,'refusals',refusals,flush=True)
print('shape_sha256',digest.hexdigest())
