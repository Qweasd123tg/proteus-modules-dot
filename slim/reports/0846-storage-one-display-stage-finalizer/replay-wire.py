"""Same-job replay/Display/Resume differential, serial one exact binary at a time."""
import collections, json, subprocess, uuid, tempfile, select, hashlib, itertools, copy
from pathlib import Path
def uid(key):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'arch175-'+str(key)))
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

import sys
import sqlite3,re

def run(exe,backend,workspace,large=False,discard=False):
    trace=[]; names={}
    def dynamic_path(path):
        for token in re.findall(r'(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',path or ''):
            if token not in names:
                assert uuid.UUID(token).version==4
                names[token]=f'<slot:{len(names)}>'
    def norm(obj):
        if isinstance(obj,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in obj.items()}
        if isinstance(obj,(tuple,list)):return [norm(v) for v in obj]
        if isinstance(obj,str):
            for raw,label in names.items():obj=obj.replace(raw,label)
        return obj
    def label(token,name):
        assert uuid.UUID(token).version==4
        names.setdefault(token,name)
    with tempfile.TemporaryDirectory(prefix='arch175-replay.') as tmp:
        temp=Path(tmp);config=temp/'cfg';ws=workspace;config.mkdir()
        names[str(ws)]='<workspace>'
        names[tmp]='<root>';names[temp.name]='<parent>'
        def msg(i):
            row=message(i)
            if large or discard:
                row['parts'][0]['payload']['Text']['text']=('big display '+str(i)+' ')+'x'*(128*1024)
            return row
        with Worker(exe,trace,backend) as w:
            d=w.call('create',config_root=str(config),workspace_path=str(ws),
                     session_id=uid('session-'+backend),parent_session_id=None)['descriptor']
            s=d['session']
            acquired=w.call('acquire_writer',session=s)
            lease=acquired['lease'];rev=acquired['revision']
            label(lease['generation'],'<generation>');label(lease['token'],'<writer1>')
            def commit(i,kind,payload,execution=None,turn=None):
                nonlocal rev
                response=w.call('commit',commit=dict(lease=lease,operation_id=uid('row'+str(i)),expected=rev,
                    timestamp_ms=1000+i,attribution=dict(execution_id=execution,thread_id=uid('thread'),turn_id=turn),
                    entry=dict(kind=kind,payload=payload)))['ack']
                rev=response['revision']
                assert rev['session_seq']==i
                return response
            def hist(i,m):
                h=rev['history_revision']
                return commit(i,'history_mutated',dict(previous_revision=h,new_revision=h+1,mutation='append',messages=[m],compaction=None,tool_results=[]))
            if discard:
                rows=[hist(i,msg(i)) for i in range(1,35)]
            else:
                rows=[hist(1,msg(1))]
                rows.append(commit(2,'turn_opened',dict(task=dict(text='fixture',cwd=str(ws)),intent=None,
                             base_history_revision=1,module_epoch=0,config_snapshot={}),uid('execution'),uid('turn')))
                rows.append(commit(3,'turn_settled',dict(status='success',output=dict(text='done',metadata=None),error=None),
                             turn=uid('turn')))
                rows.append(hist(4,msg(4)))
                if large:
                    rows.extend(hist(i,msg(i)) for i in range(5,11))
            wanted=[row['record']['entry']['payload']['messages'][0] for row in rows
                    if row['record']['entry']['kind']=='history_mutated']
            assert w.call('hibernate_writer',lease=lease)['result']=='done'
            resumed=w.call('resume',lease=lease)['state']
            assert resumed['conversation']['messages']==wanted
            assert resumed['conversation']['revision']==rev
            w.call('release_writer',lease=lease)
        root=Path(d['local_path'])
        def physical():
            if backend=='jsonl':
                raw=(root/'journal.jsonl').read_bytes()
                if large:
                    assert 1024*1024 <= len(raw) < 2*1024*1024
                elif discard:
                    assert 4*1024*1024 <= len(raw) < 5*1024*1024
                return [raw]
            if backend=='sqlite':
                with sqlite3.connect(f'file:{root / "journal.sqlite"}?mode=ro',uri=True) as db:
                    got=db.execute('select sequence,payload from journal order by sequence').fetchall()
                    checkpoint=db.execute('select seq,length(fold) from storage_checkpoint').fetchone()
                assert [seq for seq,_ in got]==[1,2,3,4] and checkpoint[0]==3 and checkpoint[1]>0
                return [raw for _,raw in got]
            return []
        before=physical()
        if large or discard:
            # Exercise both actual callers of JSONL staging. A verified read
            # can rebuild this disposable projection without touching history.
            checkpoint=root/'.storage-display-v1'
            assert checkpoint.is_file()
            checkpoint.unlink()
        if discard:
            def read_fallback(w, marker):
                assert w.call('open_display_snapshot',session=s)['projection'] is None
                snapshot=w.call('open_snapshot',session=s)['snapshot']
                label(snapshot['snapshot_id'],marker)
                assert snapshot['revision']==rev
                assert snapshot['content_sha256']==hashlib.sha256(before[0]).hexdigest()
                seen=[]; after=0; pages=0
                while after is not None:
                    page=w.call('read_records',snapshot=snapshot,after_seq=after,limit=64)['page']
                    assert page['snapshot']==snapshot and page['records']
                    assert page['next_after_seq'] is None or page['next_after_seq']>after
                    after=page['next_after_seq']; pages+=1
                    assert pages<=2
                    seen.extend(page['records'])
                assert pages==2 and seen==[r['record'] for r in rows]
                w.call('release_snapshot',snapshot=snapshot)
                w.call('read_records',snapshot=snapshot,after_seq=0,limit=64,error='expired or unknown')
            with Worker(exe,trace,backend) as w:
                assert w.call('open',path=str(root))['descriptor']['session']==s
                read_fallback(w, '<canonical-cold>')
                assert not checkpoint.exists()
                acquired=w.call('acquire_writer',session=s)
                label(acquired['lease']['token'],'<writer2>')
                assert acquired['revision']==rev
                w.call('release_writer',lease=acquired['lease'])
                assert checkpoint.exists()
                read_fallback(w, '<canonical-with-checkpoint>')
                assert checkpoint.exists()
            assert physical()==before
            trace.append(('canonical-row-digests',[hashlib.sha256(raw).hexdigest() for raw in before]))
            return norm(trace)
        with Worker(exe,trace,backend) as w:
            fresh=w.call('open',path=str(root))['descriptor']
            dynamic_path(fresh.get('record_location') if backend=='conversation' else None)
            assert fresh['session']==s
            proj=w.call('open_display_snapshot',session=s)['projection']
            snapshot=proj['snapshot'];label(snapshot['snapshot_id'],'<display>')
            if before:
                assert snapshot['content_sha256']==hashlib.sha256(b''.join(before)).hexdigest()
            assert snapshot['revision']==rev
            assert proj['state']==resumed
            display=w.call('read_display_records',snapshot=snapshot,after_seq=0,limit=32)['page']
            assert display['records']==[row['record'] for row in rows] and display['next_after_seq'] is None
            normal=w.call('read_records',snapshot=snapshot,after_seq=0,limit=32)['page']
            assert normal['records']==display['records']
            assert w.call('read_conversation',snapshot=snapshot,point=dict(kind='current'))['conversation']==resumed['conversation']
            w.call('release_snapshot',snapshot=snapshot)
            w.call('read_display_records',snapshot=snapshot,after_seq=0,limit=32,error='expired or unknown')
            if large:
                assert checkpoint.is_file()
                warm=w.call('open_display_snapshot',session=s)['projection']
                label(warm['snapshot']['snapshot_id'],'<cached-display>')
                assert warm['state']==resumed
                assert warm['snapshot']['content_sha256']==snapshot['content_sha256']
                cached=w.call('read_display_records',snapshot=warm['snapshot'],after_seq=0,limit=32)['page']
                assert cached['records']==display['records'] and cached['next_after_seq'] is None
                w.call('release_snapshot',snapshot=warm['snapshot'])
            acquired=w.call('acquire_writer',session=s)
            label(acquired['lease']['token'],'<writer2>')
            assert acquired['revision']==rev
            assert w.call('resume',lease=acquired['lease'])['state']==resumed
            assert w.call('commit_status',session=s,operation_id=rows[-1]['record']['record_id'])['ack']==rows[-1]
            w.call('release_writer',lease=acquired['lease'])
        assert physical()==before
        trace.append(('canonical-row-digests',
            [hashlib.sha256(raw).hexdigest() for raw in before]))
        return norm(trace)

variant, scenario, program, workspace=sys.argv[1:]
large=scenario=='jsonl-large'
discard=scenario=='jsonl-discard'
backend='jsonl' if large or discard else scenario
result=run(Path(program).resolve(strict=True),backend,Path(workspace).resolve(strict=True),large,discard)
bytes_=json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
print('backend',scenario,'variant',variant,'replies',len(result)-1,
    'refusals',sum(isinstance(msg,dict) and 'code' in msg and 'message' in msg for _,msg in result),
    'sha256',hashlib.sha256(bytes_).hexdigest())
if not (large or discard):print(bytes_.decode())
