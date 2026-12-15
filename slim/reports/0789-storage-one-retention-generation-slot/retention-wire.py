from pathlib import Path
from wire import Worker, append, uid
import base64, hashlib, itertools, json, sys, tempfile, uuid

def one(creator, reader, has_blob):
    trace=[]
    fixes={}
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(tuple,list)): return [norm(v) for v in x]
        if isinstance(x,str):
            for target,replace in fixes.items():x=x.replace(target,replace)
            return x
        return x
    with tempfile.TemporaryDirectory(prefix='arch167-retention.') as temp:
        root=Path(temp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        fixes[temp]='<root>'; fixes[root.name]='<root-name>'
        leases=[]
        def state_of(paths):
            return tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in paths)
        sid=uid('retention-'+str(has_blob))
        with Worker(creator, trace) as w:
            old=w.call('create',config_root=str(cfg),workspace_path=str(ws),session_id=sid,parent_session_id=None)['descriptor']
            s=old['session']
            def inspect(): return w.call('inspect_attachment_retention',session=s)['report']
            def lease():
                l=w.call('acquire_writer',session=s)['lease']
                version=len(leases)+1
                for k in ['generation','token']:
                    val=l[k]
                    assert uuid.UUID(val).version==4
                    if val not in fixes: fixes[val]=f'<lease{version}-{k}>'
                leases.append(l)
                return l
            l=lease()
            assert inspect()=={'state':'retain_all','reason':'active'}
            assert w.call('commit',commit=append(l,1))['ack']['revision']['session_seq']==1
            journal=Path(w.call('describe',session=s)['descriptor']['record_location'])
            for i,name in enumerate(journal.parts[-3:-1]):fixes[name]=f'<slot{i}>' if len(name)==36 else name
            evidence=[journal]
            if has_blob:
                raw=b'png fixture'
                ref=dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
                uploaded=w.call('put_blob',lease=l,operation_id=uid('retention-blob'),
                                data_base64=base64.b64encode(raw).decode(),expected=ref)
                assert uploaded['blob']==ref
                media=Path(uploaded['local_path'])
                assert media.read_bytes()==raw
                evidence.append(media)
            w.call('release_writer',lease=l)
            hashes=state_of(evidence)
            good=inspect()
            assert state_of(evidence)==hashes
            assert good['state']=='inspected' and good['owner']=='conversation' and good['revision']['session_seq']==1,good
            assert len(good['images'])==int(has_blob),good
            if has_blob:
                assert good['images'][0]['image']['sha256']==ref['sha256'],good
        with Worker(reader, trace) as w:
            opened=w.call('open',path=old['local_path'])['descriptor']
            assert opened['session']==s
            assert inspect()==good
            assert inspect()==good
            assert state_of(evidence)==hashes
            l=lease()
            assert inspect()=={'state':'retain_all','reason':'active'}
            w.call('release_writer',lease=l)
            assert inspect()==good
            assert state_of(evidence)==hashes
        return norm(trace)

variants=sys.argv[1:]
assert len(variants)==2
oracles=[]
for blob in [False,True]:
    expected=None
    for a,b in itertools.product(variants,repeat=2):
        got=one(a,b,blob)
        if expected is None: expected=got;oracles.append(got)
        if got!=expected:
            for i,(x,y) in enumerate(zip(got,expected)):
                if x!=y: print('changed',i,x,y)
            raise AssertionError('wire changed')
        print('blob',blob,'workers',a,b,'replies',len(got))
data=json.dumps(oracles,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
print('oracle_bytes',len(data),'sha256',hashlib.sha256(data).hexdigest())
