"""Ordinary process-module A/B: payload lives at active owner, receipt at session."""
from pathlib import Path
from wire import Worker, append, uid
import base64, hashlib, itertools, json, sys, tempfile, uuid
 
def scenario(a,b,length):
    trace=[]; names={}; leases=[]
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(list,tuple)):
            return [norm(v) for v in x]
        if isinstance(x,str):
            for target,tag in names.items():x=x.replace(target,tag)
        return x
    def add_lease(w,s):
        l=w.call('acquire_writer',session=s)['lease'];leases.append(l)
        for field in ('generation','token'):
            assert uuid.UUID(l[field]).version == 4
            names.setdefault(l[field],f'<lease{len(leases)}-{field}>')
        return l
    raw=bytes((i*31%251 for i in range(length)))
    blob={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
    encoding=base64.b64encode(raw).decode()
    operation=uid('arch168-blob-'+str(length)); bad=uid('arch168-bad-'+str(length))
    def read(w,s):
        expected={'result':'blob_data','blob':blob,'data_base64':encoding}
        assert w.call('read_blob',session=s,blob=blob)==expected
        assert w.call('read_blob_by_hash',session=s,sha256=blob['sha256'],max_bytes=length)==expected
        w.call('read_blob',session=s,blob=dict(blob,bytes=length+1),error='blob size/hash mismatch')
        w.call('read_blob_by_hash',session=s,sha256=blob['sha256'],max_bytes=length-1,error='exceed')
    with tempfile.TemporaryDirectory(prefix='arch168-blob.') as tmp:
        root=Path(tmp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        names[tmp]='<root>';names[root.name]='<root-name>'
        with Worker(a,trace) as writer:
            d=writer.call('create',config_root=str(cfg),workspace_path=str(ws),session_id=uid('arch168-session-'+str(length)),parent_session_id=None)['descriptor']
            s=d['session']
            location=Path(d['local_path'])
            logical_receipt=location/'.storage-metadata.json'
            owner=location/'.conversation'
            l=add_lease(writer,s)
            assert writer.call('commit',commit=append(l,1))['ack']['revision']['session_seq']==1
            journal=Path(writer.call('describe',session=s)['descriptor']['record_location'])
            for i,name in enumerate(journal.parts[-3:-1]):
                if len(name)==36:
                    uuid.UUID(name); names[name]=f'<slot{i}>'
            args=dict(lease=l,operation_id=operation,data_base64=encoding,expected=blob)
            put=writer.call('put_blob',**args)
            assert put['blob']==blob
            file=owner/'images'/blob['sha256']
            assert Path(put['local_path'])==file and file.read_bytes()==raw
            persisted=logical_receipt.read_bytes()
            parsed=json.loads(persisted)
            assert set(parsed['receipts'])=={operation}
            assert set(parsed['documents'])=={'.blob-operation-'+operation}
            assert not (owner/'.storage-metadata.json').exists()
            assert writer.call('put_blob',**args)==put
            writer.call('put_blob',**dict(args,operation_id=bad,expected=dict(blob,bytes=length+1)),error='blob size/hash mismatch')
            assert logical_receipt.read_bytes()==persisted and file.read_bytes()==raw
            read(writer,s)
            writer.call('release_writer',lease=l)
        with Worker(b,trace) as reader:
            assert reader.call('open',path=d['local_path'])['descriptor']['session']==s
            read(reader,s)
            l=add_lease(reader,s)
            assert reader.call('put_blob',**dict(args,lease=l))==put
            reader.call('release_writer',lease=l)
            r=reader.call('inspect_attachment_retention',session=s)['report']
            assert r['state']=='inspected' and r['owner']=='conversation',r
            assert r['images']==[{'image':blob,'roots':['upload_receipt']}],r
            assert logical_receipt.read_bytes()==persisted and file.read_bytes()==raw
        return norm(trace)
 
v=sys.argv[1:]
assert len(v)==2
corpus=hashlib.sha256()
for n in [17,262145]:
    expected=None
    for a,b in itertools.product(v,repeat=2):
        got=scenario(a,b,n)
        if expected is None:
            expected=got
            corpus.update(json.dumps(got,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
        if got!=expected:
            for i,(x,y) in enumerate(zip(got,expected)):
                if x!=y:print('difference',i,str(x)[:320],str(y)[:320])
            raise AssertionError('wire changed')
        errors=sum('code' in msg and 'message' in msg for _,msg in got)
        print('blob',n,'workers',a,b,'replies',len(got),'expected_refusals',errors)
print('corpus_sha256',corpus.hexdigest())
