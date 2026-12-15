"""Compare the pinned repository's ordinary JSONL fixture workers."""
import collections, json, subprocess, uuid, tempfile, select, hashlib, itertools, copy
from pathlib import Path
def uid(key):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'arch144-'+str(key)))
def message(i):
    role,source = [('Assistant','model'),('User','user')][i%2]
    return dict(id=uid('m'+str(i)),role=role,phase=None,parts=[dict(part_id=uid('p'+str(i)),provenance=source,scope='conversation',payload={'Text':{'text':f'{i} привет ✓\n'+('abc'*i)}})],name=None,tool_call_id=None,metadata=None)
def append(lease,i):
    return dict(lease=lease,operation_id=uid('r'+str(i)),expected=dict(session_seq=i-1,history_revision=i-1),timestamp_ms=1000+i,attribution=dict(execution_id=None,thread_id=uid('thread'),turn_id=None),entry=dict(kind='history_mutated',payload=dict(previous_revision=i-1,new_revision=i,mutation='append',messages=[message(i)],compaction=None,tool_results=[])))
class Worker:
    def __init__(self,source,trace):
        self.child=subprocess.Popen(['./worker-'+source],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.trace,self.seq=trace,0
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
        ex=dict(slot='session_storage',module_id='jsonl')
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

def run(writer,reader,n):
    trace=[]; names={}; snapshots=0
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(tuple,list)):return [norm(v) for v in x]
        if isinstance(x,str):
            for raw,label in names.items():x=x.replace(raw,label)
        return x
    def label(x,t):
        assert uuid.UUID(x).version==4
        names.setdefault(x,t)
    def snapshot(w,s):
        nonlocal snapshots
        q=w.call('open_snapshot',session=s)['snapshot']
        snapshots+=1;label(q['snapshot_id'],f'<snapshot{snapshots}>')
        assert q['revision']=={'session_seq':1,'history_revision':1}
        return q
    def reads(w,s,row):
        q=snapshot(w,s)
        page=w.call('read_records',snapshot=q,after_seq=0,limit=1)['page']
        assert page['snapshot']==q and page['next_after_seq'] is None
        assert page['records']==[row]
        assert w.call('read_records',snapshot=q,after_seq=0,limit=1)['page']==page
        assert w.call('read_conversation',snapshot=q,point={'kind':'current'})['conversation']['messages']==row['entry']['payload']['messages']
        tail=w.call('read_display_tail',session=s,source=None)
        assert tail['records']==[row] and not tail['source_matches'],[r['session_seq'] for r in tail['records']]
        w.call('release_snapshot',snapshot=q)
        w.call('read_records',snapshot=q,after_seq=0,limit=1,error='expired or unknown')
    with tempfile.TemporaryDirectory(prefix='arch172-journal.') as tmp:
        root=Path(tmp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        names[tmp]='<root>';names[root.name]='<root-name>'
        with Worker(writer,trace) as w:
            d=w.call('create',config_root=str(cfg),workspace_path=str(ws),
                     session_id=uid('arch172-'+str(n)),parent_session_id=None)['descriptor']
            s=d['session']
            lease=w.call('acquire_writer',session=s)['lease']
            label(lease['generation'],'<generation>');label(lease['token'],'<token>')
            c=append(lease,1)
            c['entry']['payload']['messages'][0]['parts'][0]['payload']['Text']['text']='W'*n
            ack=w.call('commit',commit=c)['ack']
            row=ack['record']
            assert w.call('commit',commit=c)['ack']==ack
            w.call('release_writer',lease=lease)
        path=Path(d['local_path']);journal=path/'journal.jsonl'
        line=json.loads(journal.read_bytes())
        assert line['payload']['storage']==('inline' if n<256*1024 else 'blob')
        blobs=path/'blobs'
        paths=[journal]+sorted(p for p in blobs.rglob('*') if p.is_file())
        if n>=256*1024:assert any(p.parent.name=='shared' for p in paths)
        def persisted():return tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in paths)
        before=persisted()
        with Worker(reader,trace) as w:
            assert w.call('open',path=d['local_path'])['descriptor']['session']==s
            reads(w,s,row)
            assert w.call('commit_status',session=s,operation_id=c['operation_id'])['ack']==ack
        assert persisted()==before
        trace.append(('physical-digests',before))
        return norm(trace)

variants=sys.argv[1:]
assert len(variants)==2
corpus=hashlib.sha256()
for n in [48,319489]:
    expected=None
    for a,b in itertools.product(variants,repeat=2):
        result=run(a,b,n)
        if expected is None:
            expected=result;corpus.update(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
        if result!=expected:
            for i,(x,y) in enumerate(zip(result,expected)):
                if x!=y:print('difference',i,str(x)[:260],str(y)[:260])
            raise AssertionError('wire changed')
        refusals=sum(isinstance(msg,dict) and 'code' in msg and 'message' in msg for _,msg in result)
        print('body',n,'workers',a,b,'replies',len(result)-1,'refusals',refusals)
print('corpus_sha256',corpus.hexdigest())
