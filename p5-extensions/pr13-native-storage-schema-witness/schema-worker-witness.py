"""P5 PR13 design witness via actual stock metadata sidecar. No new host or worker grants."""
import json, os, pathlib, select, shutil, subprocess, tempfile, uuid
from contextlib import contextmanager
from hashlib import sha256
from argparse import ArgumentParser
a=ArgumentParser();a.add_argument('worker',type=pathlib.Path);a.add_argument('scratch',type=pathlib.Path)
args=a.parse_args();w=args.worker.resolve()
with w.open('rb') as f:
    h=sha256()
    while c:=f.read(1048576): h.update(c)
assert h.hexdigest()=='9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199'
floor=2**31
def avail():
    return shutil.disk_usage(args.scratch).free
def fresh(): return str(uuid.uuid4())
@contextmanager
def client(module):
    p=subprocess.Popen([w],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,env={"PATH":os.defpath,"HOME":str(args.scratch)})
    sequence=0
    def frame(method,params):
        nonlocal sequence
        id=f'h:1:{sequence}';sequence+=1
        p.stdin.write(json.dumps(dict(jsonrpc='2.0',id=id,method=method,params=params))+'\n');p.stdin.flush()
        assert select.select([p.stdout],[],[],4)[0],f'{method} timeout'
        res=json.loads(p.stdout.readline());assert res.get('id')==id
        return res
    def run(op,allow_error=False,**kw):
        id=f'h:1:{sequence}'
        res=frame('execute',dict(export=dict(slot='session_storage',module_id=module),
                   lineage=dict(root_invocation_id=id,parent_invocation_id=None,depth=0),params=dict(operation=op,**kw)))
        if allow_error:
            assert 'error' in res and 'result' not in res,res
            return res['error']
        assert 'result' in res and 'error' not in res,res
        return res['result']
    try:
        assert 'result' in frame('initialize',dict(protocol_version='v3',component_id='storage-test',exports=[dict(
            slot='session_storage',module_id=module,contract_version='v2',composition='select_one',module_config={},host_features=[])]))
        yield run
    finally:
        p.stdin.close()
        try: p.wait(timeout=4)
        except subprocess.TimeoutExpired: p.kill();p.wait();raise
        assert p.returncode==0,p.returncode

# Only the fixture controller interprets a fixed private envelope.
# Reads are performed by the trusted driver, never by an external hook/tool.
KEY = 'fixture_private_outline_settings'
SIBLING = 'fixture_peer_settings'
OWNER = 'fixture-outline'
SCOPE = 'fixture-workspace'

def value(version, generation, revision, columns):
    out = dict(owner=OWNER, scope=SCOPE, version=version,
               generation=generation, revision=revision, columns=columns)
    if version == 2:
        out['wrap'] = True
    return out

def fixture_handle(document):
    return tuple(document['value'][k] for k in ('scope','owner','version','generation'))

def scoped_read(document, handle):
    if fixture_handle(document) != handle:
        return None
    return document['value']['columns']

for mode in ('jsonl', 'sqlite'):
    assert avail()>floor+1024*1024,'insufficient fixture margin'
    with tempfile.TemporaryDirectory(dir=args.scratch,prefix='p5-schema-native-worker-') as td:
        root=pathlib.Path(td)
        cfg=root/'config'
        workplace=root/'workspace'
        cfg.mkdir()
        workplace.mkdir()
        before=value(1,4,20,80)
        edit=value(1,4,21,100)
        migrate=value(2,5,22,100)
        recreate=value(1,6,23,90)

        with client(mode) as run:
            session=run('create',config_root=str(cfg),workspace_path=str(workplace),
                        session_id=fresh(),parent_session_id=None)['descriptor']['session']
            lease=run('acquire_writer',session=session)['lease']
            first=run('compare_exchange_metadata',lease=lease,operation_id=fresh(),key=KEY,
                      expected_etag=None,value=before)['document']
            other=run('compare_exchange_metadata',lease=lease,operation_id=fresh(),key=SIBLING,
                      expected_etag=None,value={'columns':130})['document']
            old=fixture_handle(first)
            assert scoped_read(first,old)==80

        edit_id=fresh()
        with client(mode) as run:
            lease=run('acquire_writer',session=session)['lease']
            assert run('read_metadata',session=session,key=KEY)['document']==first
            edit_doc=run('compare_exchange_metadata',lease=lease,operation_id=edit_id,key=KEY,
                         expected_etag=first['etag'],value=edit)['document']
            assert scoped_read(edit_doc,old)==100

        with client(mode) as run:
            lease=run('acquire_writer',session=session)['lease']
            assert run('read_metadata',session=session,key=KEY)['document']==edit_doc
            migrated=run('compare_exchange_metadata',lease=lease,operation_id=fresh(),key=KEY,
                         expected_etag=edit_doc['etag'],value=migrate)['document']
            second=fixture_handle(migrated)
            assert scoped_read(migrated,old) is None and scoped_read(migrated,second)==100

        with client(mode) as run:
            lease=run('acquire_writer',session=session)['lease']
            actual=run('read_metadata',session=session,key=KEY)['document']
            assert actual==migrated and scoped_read(actual,old) is None
            # Existing store returns the historical receipt to the admitted test driver.
            # It is not the current schema and must not be used to bind a new handle.
            historical=run('compare_exchange_metadata',lease=lease,operation_id=edit_id,key=KEY,
                           expected_etag=first['etag'],value=edit)['document']
            assert historical==edit_doc
            assert run('read_metadata',session=session,key=KEY)['document']==migrated
            last=run('compare_exchange_metadata',lease=lease,operation_id=fresh(),key=KEY,
                     expected_etag=migrated['etag'],value=recreate)['document']

        with client(mode) as run:
            actual=run('read_metadata',session=session,key=KEY)['document']
            assert actual==last and actual['value']['version']==before['version']
            assert scoped_read(actual,old) is None and scoped_read(actual,second) is None
            assert scoped_read(actual,fixture_handle(actual))==90
            assert run('read_metadata',session=session,key=SIBLING)['document']==other
        print(f'{mode}: five stock storage-worker processes exited normally; schema generation fence held across V1→V2→V1; sibling unchanged')
