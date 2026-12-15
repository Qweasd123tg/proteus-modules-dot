"""Real worker: admitted writer's owner rebinding, retry and persisted media."""
from pathlib import Path
from wire import Worker, append, uid
import base64, hashlib, itertools, json, sqlite3, sys, tempfile, uuid

def scenario(a,b,older_location):
    trace=[]; names={}
    def norm(x):
        if isinstance(x,dict):
            return {k:('<'+k+'>' if k in ('created_at_ms','updated_at_ms') else norm(v)) for k,v in x.items()}
        if isinstance(x,(tuple,list)):return [norm(v) for v in x]
        if isinstance(x,str):
            for raw,name in names.items():x=x.replace(raw,name)
        return x
    def label(value,name):
        assert uuid.UUID(value).version==4
        names.setdefault(value,name)
    encoded='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+Z+ioAAAAASUVORK5CYII='
    raw=base64.b64decode(encoded)
    blob={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
    variant='legacy-location' if older_location else 'current-location'
    with tempfile.TemporaryDirectory(prefix='arch171-owner.') as tmp:
        root=Path(tmp);cfg=root/'cfg';ws=root/'ws';cfg.mkdir();ws.mkdir()
        names[tmp]='<root>'; names[root.name]='<root-name>'
        with Worker(a,trace) as w:
            d=w.call('create',config_root=str(cfg),workspace_path=str(ws),
                     session_id=uid('arch171-'+variant),parent_session_id=None)['descriptor']
            s=d['session'];logical=Path(d['local_path'])
            lease=w.call('acquire_writer',session=s)['lease']
            label(lease['generation'],'<generation>');label(lease['token'],'<lease>')
            uploaded=w.call('put_blob',lease=lease,operation_id=uid('arch171-put'),
                            data_base64=encoded,expected=blob)
            managed=logical/'.conversation'/'images'/blob['sha256']
            assert uploaded['blob']==blob and Path(uploaded['local_path'])==managed
            assert managed.read_bytes()==raw
            original=logical/'images'/blob['sha256'] if older_location else managed
            c=append(lease,1)
            c['entry']['payload']['messages'][0]['parts'][0]['payload']={'Image':{'image':{
                'id':blob['sha256'],'path':str(original),'mime_type':'image/png','name':'fixture.png'}}}
            expected=json.loads(json.dumps(c['entry']['payload']['messages']))
            expected[0]['parts'][0]['payload']['Image']['image']['path']=str(managed)
            ack=w.call('commit',commit=c)['ack']
            assert ack==w.call('commit',commit=c)['ack']
            assert ack['record']['entry']['payload']['messages']==expected
            w.call('commit',commit=dict(c,timestamp_ms=c['timestamp_ms']+1),error='conflicts with earlier content')
            journal=Path(w.call('describe',session=s)['descriptor']['record_location'])
            for i,name in enumerate(journal.parts[-3:-1]):
                if len(name)==36:
                    uuid.UUID(name);names[name]=f'<internal-slot{i}>'
            committed=w.call('resume',lease=lease)['state']
            assert committed['conversation']['messages']==expected
            w.call('hibernate_writer',lease=lease)
            assert w.call('resume',lease=lease)['state']==committed
            assert w.call('commit',commit=c)['ack']==ack
            w.call('release_writer',lease=lease)
        ledger=logical/'.storage-metadata.json'
        files=[journal,ledger,managed]
        def state():return tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in files)
        before=state()
        with sqlite3.connect(journal.as_uri()+'?mode=ro&immutable=1',uri=True) as db:
            [(ordinal,body)]=db.execute("SELECT sequence,payload FROM journal ORDER BY sequence").fetchall()
        assert ordinal==1 and len(body)>48
        raw_fingerprint=hashlib.sha256(body[48:]).hexdigest()
        assert json.loads(body[48:])==ack['record']
        with Worker(b,trace) as w:
            assert w.call('open',path=d['local_path'])['descriptor']['session']==s
            assert w.call('commit_status',session=s,operation_id=c['operation_id'])['ack']==ack
            assert w.call('read_blob',session=s,blob=blob)['data_base64']==encoded
            snap=w.call('open_snapshot',session=s)['snapshot']
            label(snap['snapshot_id'],'<snapshot>')
            assert snap['content_sha256']==raw_fingerprint
            names[raw_fingerprint]='<validated-digest-of-row-with-random-path>'

            assert w.call('read_conversation',snapshot=snap,point={'kind':'current'})['conversation']['messages']==expected
            assert w.call('read_records',snapshot=snap,after_seq=0,limit=3)['page']['records']==[ack['record']]
            w.call('release_snapshot',snapshot=snap)
            report=w.call('inspect_attachment_retention',session=s)['report']
            assert report['state']=='inspected' and report['owner']=='conversation'
            assert report['images']==[{'image':blob,'roots':['history_record','current_history','upload_receipt']}],report
        assert state()==before
        return norm(trace)

v=sys.argv[1:]
assert len(v)==2
corpus=hashlib.sha256()
for legacy in [False,True]:
    expected=None
    for a,b in itertools.product(v,repeat=2):
        got=scenario(a,b,legacy)
        if expected is None:
            expected=got;corpus.update(json.dumps(got,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
        if got!=expected:
            for i,(x,y) in enumerate(zip(got,expected)):
                if x!=y:print('difference',i,str(x)[:280],str(y)[:280])
            raise AssertionError('wire changed')
        failures=sum('code' in msg and 'message' in msg for _,msg in got)
        print('cached_legacy_location',legacy,'workers',a,b,'replies',len(got),'refusals',failures)
print('corpus_sha256',corpus.hexdigest())
