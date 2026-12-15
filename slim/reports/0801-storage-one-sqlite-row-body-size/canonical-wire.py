"""Normal Conversation read/display-tail A/B, with persisted SQLite witness."""
from pathlib import Path
from wire import Worker, append, uid
import hashlib, itertools, json, sys, tempfile, uuid
 
def scenario(a,b,n):
    trace=[]; names={}
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(list,tuple)):return [norm(v) for v in x]
        if isinstance(x,str):
            for target,tag in names.items():x=x.replace(target,tag)
        return x
    def label(val,tag):
        assert uuid.UUID(val).version == 4
        names.setdefault(val,tag)
    def tail(w,s,seqs):
        t=w.call('read_display_tail',session=s,source=None)
        assert [r['session_seq'] for r in t['records']]==seqs,[r['session_seq'] for r in t['records']]
        assert not t['source_matches']
    def record_history(w,s,rows):
        snap=w.call('open_snapshot',session=s)['snapshot']; label(snap['snapshot_id'],'<snapshot>')
        assert snap['revision']=={'session_seq':3,'history_revision':3}
        page=w.call('read_records',snapshot=snap,after_seq=0,limit=8)['page']
        assert page['records']==rows and page['next_after_seq'] is None and page['snapshot']==snap
        w.call('release_snapshot',snapshot=snap)
        w.call('read_records',snapshot=snap,after_seq=0,limit=1,error='expired or unknown')
    with tempfile.TemporaryDirectory(prefix='arch169-canonical.') as tmp:
        root=Path(tmp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        names[tmp]='<root>'; names[root.name]='<root-name>'
        huge=n>512*1024
        rows=[]
        with Worker(a,trace) as w:
            d=w.call('create',config_root=str(cfg),workspace_path=str(ws),
                     session_id=uid('arch169-rows-'+str(n)),parent_session_id=None)['descriptor']
            s=d['session']
            l=w.call('acquire_writer',session=s)['lease']
            label(l['generation'],'<generation>'); label(l['token'],'<token>')
            tail(w,s,[])
            for i in range(1,4):
                c=append(l,i)
                if i==2:c['entry']['payload']['messages'][0]['parts'][0]['payload']['Text']['text']='z'*n
                ack=w.call('commit',commit=c)['ack']
                rows.append(ack['record'])
                assert ack==w.call('commit',commit=c)['ack']
                if i==1:
                    journal=Path(w.call('describe',session=s)['descriptor']['record_location'])
                    assert journal.name=='conversation.sqlite' and journal.is_file()
                    for j,name in enumerate(journal.parts[-3:-1]):
                        if len(name)==36:uuid.UUID(name);names[name]=f'<slot{j}>'
                tail(w,s,[1] if i==1 else (([] if huge else [1,2]) if i==2 else ([3] if huge else [1,2,3])))
            w.call('release_writer',lease=l)
        stable=hashlib.sha256(journal.read_bytes()).hexdigest()
        with Worker(b,trace) as w:
            assert w.call('open',path=d['local_path'])['descriptor']['session']==s
            tail(w,s,[3] if huge else [1,2,3])
            record_history(w,s,rows)
            for expected in rows:
                ack=w.call('commit_status',session=s,operation_id=expected['record_id'])['ack']
                assert ack['record']==expected
            assert w.call('commit_status',session=s,operation_id=uid('arch169-missing'))['ack'] is None
        assert hashlib.sha256(journal.read_bytes()).hexdigest()==stable
        return norm(trace)
 
v=sys.argv[1:]
assert len(v)==2
corpus=hashlib.sha256()
for n in [32,540672]:
    expected=None
    for a,b in itertools.product(v,repeat=2):
        got=scenario(a,b,n)
        if expected is None:
            expected=got
            corpus.update(json.dumps(got,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
        if got!=expected:
            for i,(x,y) in enumerate(zip(got,expected)):
                if x!=y:print('difference',i,str(x)[:280],str(y)[:280])
            raise AssertionError('wire changed')
        failures=sum('code' in msg and 'message' in msg for _,msg in got)
        print('body',n,'workers',a,b,'replies',len(got),'refusals',failures)
print('corpus_sha256',corpus.hexdigest())
