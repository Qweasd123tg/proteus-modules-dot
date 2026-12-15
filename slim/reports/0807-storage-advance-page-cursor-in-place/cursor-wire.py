"""Real Conversation workers: durable rows with interleaved pinned pages and resume."""
from pathlib import Path
from wire import Worker, append, uid
import hashlib, itertools, json, sys, tempfile, uuid

def run(a,b,n):
    trace=[]; refs={}; snapshots=0
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(list,tuple)):return [norm(v) for v in x]
        if isinstance(x,str):
            for target,tag in refs.items():x=x.replace(target,tag)
        return x
    def label(x,t):
        assert uuid.UUID(x).version==4
        refs.setdefault(x,t)
    def snapshot(w,s,length):
        nonlocal snapshots
        z=w.call('open_snapshot',session=s)['snapshot']
        assert z['revision']=={'session_seq':length,'history_revision':length}
        snapshots+=1;label(z['snapshot_id'],f'<snapshot{snapshots}>')
        return z
    def page(w,z,after,expected,last,count=1):
        p=w.call('read_records',snapshot=z,after_seq=after,limit=count)['page']
        assert p['snapshot']==z and p['records']==expected and p['next_after_seq']==last
    with tempfile.TemporaryDirectory(prefix='arch170-cursor.') as tmp:
        root=Path(tmp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        refs[tmp]='<root>';refs[root.name]='<root-name>'
        rows=[];messages=[]
        with Worker(a,trace) as w:
            d=w.call('create',config_root=str(cfg),workspace_path=str(ws),
                     session_id=uid('arch170-session-'+str(n)),parent_session_id=None)['descriptor']
            s=d['session']; l=w.call('acquire_writer',session=s)['lease']
            label(l['generation'],'<generation1>');label(l['token'],'<token1>')
            old=None
            for i in range(1,5):
                c=append(l,i)
                text=c['entry']['payload']['messages'][0]['parts'][0]['payload']['Text']
                if i==2: text['text']='r'*n
                messages.append(c['entry']['payload']['messages'][0])
                ack=w.call('commit',commit=c)['ack']
                rows.append(ack['record'])
                assert w.call('commit',commit=c)['ack']==ack
                if i==1:
                    journal=Path(w.call('describe',session=s)['descriptor']['record_location'])
                    assert journal.name=='conversation.sqlite' and journal.is_file()
                    for j,name in enumerate(journal.parts[-3:-1]):
                        if len(name)==36:uuid.UUID(name);refs[name]=f'<slot{j}>'
                    old=snapshot(w,s,1)
            live=snapshot(w,s,4)
            assert w.call('compare_snapshots',snapshot=live,prefix=old)['matches']
            assert not w.call('compare_snapshots',snapshot=old,prefix=live)['matches']
            page(w,live,0,rows[:1],1)
            page(w,old,0,rows[:1],None)
            page(w,live,1,rows[1:2],2)
            page(w,live,1,rows[1:2],2)
            page(w,live,2,rows[2:3],3)
            page(w,old,1,[],None)
            page(w,live,3,rows[3:],None)
            assert w.call('read_conversation',snapshot=old,point={'kind':'current'})['conversation']['messages']==messages[:1]
            assert w.call('read_conversation',snapshot=live,point={'kind':'current'})['conversation']['messages']==messages
            r=w.call('resume',lease=l)
            assert r['state']['conversation']['messages']==messages
            w.call('hibernate_writer',lease=l)
            assert w.call('resume',lease=l)==r
            w.call('release_snapshot',snapshot=old)
            w.call('read_records',snapshot=old,after_seq=0,limit=1,error='expired or unknown')
            w.call('release_snapshot',snapshot=live)
            w.call('release_writer',lease=l)
        stable=hashlib.sha256(journal.read_bytes()).hexdigest()
        with Worker(b,trace) as w:
            assert w.call('open',path=d['local_path'])['descriptor']['session']==s
            cold=snapshot(w,s,4)
            assert cold['content_sha256']==live['content_sha256']
            for i in range(4):
                page(w,cold,i,rows[i:i+1],i+1 if i<3 else None)
            page(w,cold,0,rows,None,count=8)
            assert w.call('read_conversation',snapshot=cold,point={'kind':'current'})['conversation']['messages']==messages
            w.call('release_snapshot',snapshot=cold)
            for original in rows:
                assert w.call('commit_status',session=s,operation_id=original['record_id'])['ack']['record']==original
        assert hashlib.sha256(journal.read_bytes()).hexdigest()==stable
        return norm(trace)

v=sys.argv[1:]
assert len(v)==2
corpus=hashlib.sha256()
for n in [48,265217]:
    witness=None
    for a,b in itertools.product(v,repeat=2):
        out=run(a,b,n)
        if witness is None:
            witness=out;corpus.update(json.dumps(out,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
        if out!=witness:
            for i,(x,y) in enumerate(zip(out,witness)):
                if x!=y:print('difference',i,str(x)[:280],str(y)[:280])
            raise AssertionError('wire changed')
        refusals=sum('code' in msg and 'message' in msg for _,msg in out)
        print('body',n,'workers',a,b,'replies',len(out),'refusals',refusals)
print('corpus_sha256',corpus.hexdigest())
