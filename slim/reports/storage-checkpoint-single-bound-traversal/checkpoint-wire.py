"""A/B physical JSONL and SQLite hibernate, checkpoint and restart."""
import collections, json, subprocess, uuid, tempfile, select, hashlib, itertools, copy
from pathlib import Path
def uid(key):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'arch173-'+str(key)))
def message(i):
    role,source = [('Assistant','model'),('User','user')][i%2]
    return dict(id=uid('m'+str(i)),role=role,phase=None,parts=[dict(part_id=uid('p'+str(i)),provenance=source,scope='conversation',payload={'Text':{'text':f'{i} привет ✓\n'+('abc'*i)}})],name=None,tool_call_id=None,metadata=None)
def append(lease,i):
    return dict(lease=lease,operation_id=uid('r'+str(i)),expected=dict(session_seq=i-1,history_revision=i-1),timestamp_ms=1000+i,attribution=dict(execution_id=None,thread_id=uid('thread'),turn_id=None),entry=dict(kind='history_mutated',payload=dict(previous_revision=i-1,new_revision=i,mutation='append',messages=[message(i)],compaction=None,tool_results=[])))
class Worker:
    def __init__(self,source,trace,backend):
        self.child=subprocess.Popen(['./worker-'+source],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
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
        assert select.select([self.child.stdout],[],[],40)[0]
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
import sqlite3
LIMIT=16*1024*1024

def run(writer,reader,backend,n):
    trace=[]; names={}
    # Respect the stock 8 MiB process frame cap. The session crosses
    # 16 MiB across a series of ordinary, independently accepted appends.
    step=4*1024*1024
    chunks=[min(step,n-i) for i in range(0,n,step)]
    last=len(chunks)+1
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(tuple,list)):return [norm(v) for v in x]
        if isinstance(x,str):
            if len(x)>4096 and x.startswith(('x'*32,'y'*32)):
                b=x.encode();return {'length':len(b),'sha256':hashlib.sha256(b).hexdigest()}
            for raw,label in names.items():x=x.replace(raw,label)
        return x
    def label(x,t):
        assert uuid.UUID(x).version==4
        names.setdefault(x,t)
    with tempfile.TemporaryDirectory(prefix='arch173-checkpoint.') as tmp:
        root=Path(tmp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        names[tmp]='<root>';names[root.name]='<root-name>'
        with Worker(writer,trace,backend) as w:
            d=w.call('create',config_root=str(cfg),workspace_path=str(ws),
                     session_id=uid(backend+':'+str(n)),parent_session_id=None)['descriptor']
            s=d['session']
            lease=w.call('acquire_writer',session=s)['lease']
            label(lease['generation'],'<generation>');label(lease['token'],'<token>')
            for i,chunk in enumerate(chunks,1):
                c=append(lease,i);m=c['entry']['payload']['messages'][0]
                m['parts'][0]['payload']['Text']['text']='x'*chunk
                row=w.call('commit',commit=c)['ack']['record']
                assert row['entry']['payload']['messages']==[m] and row['session_seq']==i
            assert w.call('hibernate_writer',lease=lease)['result']=='done'
            assert w.call('hibernate_writer',lease=lease)['result']=='done'
            second=append(lease,last)
            second_row=w.call('commit',commit=second)['ack']['record']
            assert second_row['session_seq']==last
            w.call('release_writer',lease=lease)
        path=Path(d['local_path'])
        def persisted():
            if backend=='jsonl':
                paths=[path/'journal.jsonl']+sorted(p for p in (path/'blobs').rglob('*') if p.is_file())
                return [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths],None,None
            with sqlite3.connect(f'file:{path / "journal.sqlite"}?mode=ro',uri=True) as conn:
                payloads=conn.execute('select sequence,payload from journal order by sequence').fetchall()
                checkpoint=conn.execute('select seq,fold,usage,fold_checksum,usage_checksum from storage_checkpoint').fetchone()
            assert len(payloads)==last
            assert checkpoint and checkpoint[0]==len(chunks),'body series must cross the SQLite suffix threshold'
            expected_nonempty=n+4096<LIMIT
            assert bool(checkpoint[1])==expected_nonempty,(n,len(checkpoint[1]))
            seq,fold_raw,usage_raw,fold_checksum,usage_checksum=checkpoint
            prefix=uuid.UUID(s['session_id']).bytes+seq.to_bytes(8,'little')
            assert hashlib.sha256(prefix+fold_raw).hexdigest()==fold_checksum
            assert hashlib.sha256(prefix+usage_raw).hexdigest()==usage_checksum
            fold=json.loads(fold_raw) if fold_raw else None
            if fold:
                # JournalValidationState.record_ids is an im::HashSet.
                # Preserve ordering of every real history/record array.
                ids=fold['validation']['record_ids']
                assert set(ids)=={uid('r'+str(i)) for i in range(1,seq+1)}
                fold['validation']['record_ids']=sorted(ids)
            stable=lambda v:hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            return ([(seq,hashlib.sha256(body).hexdigest()) for seq,body in payloads],
                    (seq,len(fold_raw),stable(fold),stable(json.loads(usage_raw))),
                    (fold_checksum,usage_checksum))

        before=persisted()
        with Worker(reader,trace,backend) as w:
            assert w.call('open',path=d['local_path'])['descriptor']['session']==s
            view=w.call('open_snapshot',session=s)['snapshot'];label(view['snapshot_id'],'<snapshot>')
            assert view['revision']=={'session_seq':last,'history_revision':last}
            page=w.call('read_records',snapshot=view,after_seq=last-1,limit=1)['page']
            assert page['snapshot']==view and page['records']==[second_row] and page['next_after_seq'] is None
            del page
            ack=w.call('commit_status',session=s,operation_id=second['operation_id'])['ack']
            assert ack['record']==second_row
            w.call('release_snapshot',snapshot=view)
            w.call('read_records',snapshot=view,after_seq=last-1,limit=1,error='expired or unknown')
        assert persisted()==before
        trace.append(('physical-bodies-and-semantic-checkpoint-digests',before[:2]))
        return norm(trace),before[2]

a,b=sys.argv[1:]
digest=hashlib.sha256()
for backend,n in [('jsonl',196),('jsonl',LIMIT-32),('jsonl',LIMIT),('sqlite',8*1024*1024),('sqlite',LIMIT-32)]:
    expected=None
    pairs=[(a,a),(b,b)]
    if backend=='jsonl' and n<4096:pairs.extend([(a,b),(b,a)])
    for writer,reader in pairs:
        result,raw=run(writer,reader,backend,n)
        if raw: print('authenticated raw checkpoint',backend,n,writer,reader,*raw,flush=True)
        if expected is None:
            expected=result
            digest.update(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
        if result!=expected:
            for i,(x,y) in enumerate(zip(result,expected)):
                if x!=y:print('difference',i,str(x)[:260],str(y)[:260])
            raise AssertionError('checkpoint/wire changed')
        refusals=sum(isinstance(msg,dict) and 'code' in msg and 'message' in msg for _,msg in result)
        print('backend',backend,'body',n,'workers',writer,reader,'replies',len(result)-1,'refusals',refusals,flush=True)
print('checkpoint_sha256',digest.hexdigest())
