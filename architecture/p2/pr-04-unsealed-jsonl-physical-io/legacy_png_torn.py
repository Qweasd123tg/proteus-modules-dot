#!/usr/bin/env python3
"""Exercise a synthetic chat through two cold native CLI processes; writes solely under --work (new directory)."""
import argparse, base64, hashlib, json, os, select, signal, sqlite3, subprocess, sys, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
for name in ('core-cli','source','reference-worker','storage-worker','work'):
    parser.add_argument('--'+name,type=Path,required=True)
parser.add_argument('--backend',choices=('sqlite','jsonl'),required=True)
args=parser.parse_args()
cli, root, ref, storage, work = map(Path.resolve,(args.core_cli,args.source,args.reference_worker,args.storage_worker,args.work))
work.mkdir(mode=0o700)  # never reopen or change an existing directory
backend=args.backend
assert backend=='jsonl', 'torn frame fixture applies only to ordinary unsealed JSONL'
tail=b'{"proteus_0015_broken_frame":'
for name in ('home','project','xdg','state','data','cache','configdir','tmp'): (work/name).mkdir(mode=0o700)
env=dict(PATH=os.defpath,HOME=str(work/'home'),XDG_CONFIG_HOME=str(work/'configdir'),XDG_CACHE_HOME=str(work/'cache'),XDG_DATA_HOME=str(work/'data'),XDG_STATE_HOME=str(work/'state'),XDG_RUNTIME_DIR=str(work/'xdg'),TMPDIR=str(work/'tmp'),PYTHONDONTWRITEBYTECODE='1',RUST_LOG='warn')
fixtures=root/'crates/proteus-core/tests/fixtures'
pngfile=fixtures/'pixel.png'; model=fixtures/'process_model.py'; png=pngfile.read_bytes()
def hexdigest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
image_id=hexdigest(pngfile)
assert png[:8]==b'\x89PNG\r\n\x1a\n'
def uid(): return str(uuid.uuid4())
caps={k:False for k in 'supports_parallel_tool_calls supports_freeform_tools supports_json_schema supports_cache_hints supports_reasoning_config supports_file_input'.split()}
caps.update({k:True for k in 'supports_tools supports_streaming supports_system_role supports_developer_role supports_image_input'.split()})
caps.update(provider_hosted_tools=[],max_input_tokens=16000,max_output_tokens=2048)
part=dict(part_id=uid(),provenance='model',scope='conversation',payload={'Text':{'text':'fixture'}})
response=dict(messages=[dict(id=uid(),role='Assistant',metadata=None,parts=[part])],tool_calls=[],finish_reason='Stop',provider_metadata=None)
components={'workflow':{'command':str(ref),'exports':{'workflow':{'coding.single_loop':{}},'context':{'simple':{}},'policy':{'allow_all':{}}}},
            'storage':{'command':str(storage),'exports':{'session_storage':{backend:{}}},'transport':{'max_frame_bytes':134217728}},
            'vision':{'command':sys.executable,'args':['-B',str(model)],'exports':{'model':{'vision':{}}}}}
config={'active_provider':'vision','providers':{'vision':{'provider':'vision','model':'fixture','stream':True}},
        'modules':{'workflow':'coding.single_loop','context':'simple','policy':'allow_all','session_storage':backend},'agent_control':{'surface':'none'},'tools':{'enabled':[]},
        'components':components,'module_config':{'model':{'vision':{'descriptor':{'adapter_id':'vision-probe','capabilities':caps,'hosted_tools':[]},'mode':'image_probe',
                                                         'capture_path':str(work/'capture.jsonl'),'terminal':{'kind':'response','response':response}}}}}
(work/'config.json').write_text(json.dumps(config))
def http(path,data=None):
    req=urllib.request.Request(url+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer synthetic-testing-only'})
    try: return json.load(urllib.request.urlopen(req,timeout=12))
    except urllib.error.HTTPError as e: raise RuntimeError((e.code,e.read()[:300])) from None
def assert_eq(left,right):
    if left!=right: raise AssertionError('contract mismatch')
def journal_blobs(session):
    # SHA journal and WAL if present, plus exact content-addressed attachment; exclude mutable catalog/SHM/lease.
    path=Path(session); assert path.is_relative_to(work)
    journal=path/('journal.sqlite' if backend=='sqlite' else 'journal.jsonl')
    png_paths=list(path.rglob(image_id))
    assert journal.is_file() and len(png_paths)==1 and hexdigest(png_paths[0])==image_id
    files=[journal,*[f for f in [path/'journal.sqlite-wal',path/'journal.sqlite-journal'] if f.exists()],*png_paths]
    return {str(f.relative_to(path)):hexdigest(f) for f in files}
session=None; turns=[]; histories=[]; pids=[]
for i in [1,2]:
    if i==2:
        target=Path(session)/"journal.jsonl"
        prefix=target.read_bytes()
        assert prefix.endswith(b"\n") and all(json.loads(x) for x in prefix.splitlines())
        with target.open("ab") as f:
            f.write(tail)
            f.flush()
            os.fsync(f.fileno())
        assert target.read_bytes()==prefix+tail
    with (work/f'server-{i}.log').open('w') as log:
        flags=['--new-session'] if i==1 else ['--resume-session',session]
        cmd=[str(cli),'--config',str(work/'config.json'),'--cwd',str(work/'project'),*flags,'server','http','--port','0','--ready-stdout','--token','synthetic-testing-only']
        proc=subprocess.Popen(cmd,cwd=work/'project',env=env,stdout=subprocess.PIPE,stderr=log,start_new_session=True)
        try:
            pids.append(proc.pid)
            assert select.select([proc.stdout],[],[],12)[0], 'http readiness timeout'
            line=proc.stdout.readline(); assert line, 'server exited before readiness; see local server log'
            ready=json.loads(line); url=ready['origin']; assert url.startswith('http://127.0.0.1:')
            directory=http('/bootstrap')['session_dir']
            if i==2: assert_eq(session,directory)
            session=directory; url_history='/history?'+urllib.parse.urlencode({'session_dir':session})
            if i==2:
                assert target.read_bytes()==prefix+tail, "open treated a partial row as committed or repaired prematurely"
                before_read=journal_blobs(session)
                assert_eq(http(url_history),histories[0])
                assert_eq(before_read,journal_blobs(session))
            req=dict(id=f'turn-{i}',text='Describe this PNG' if i==1 else 'Do you still see the PNG?',session_dir=session)
            if i==1: req['images']=[dict(name='board.png',mime_type='image/png',data=base64.b64encode(png).decode())]
            result=http('/send',req); assert result['ok']; output=result['output']
            assert_eq(output['text'],'Images received: 1'); turns.append(output['metadata'])
            hist=http(url_history); assert_eq(len(hist),2*i); histories.append(hist)
            if i==2:
                final=target.read_bytes()
                assert final.startswith(prefix) and len(final)>len(prefix)
                assert tail not in final and all(json.loads(x) for x in final.splitlines())
            http('/shutdown',{})
        finally:
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGTERM); proc.wait(timeout=3)
assert pids[0]!=pids[1]
assert_eq(histories[1][:2],histories[0])
assert_eq(turns[0]['session_id'],turns[1]['session_id'])
rows=[json.loads(line) for line in (work/'capture.jsonl').read_text().splitlines()]
assert_eq(len(rows),2)
imgs=[[part['payload']['Image']['image'] for msg in row['messages'] for part in msg['parts'] if 'Image' in part['payload']] for row in rows]
assert len(imgs[0])==1; assert_eq(imgs[0],imgs[1]); assert_eq(imgs[0][0]['id'],image_id); assert_eq(Path(imgs[0][0]['path']).read_bytes(),png)
if backend=='sqlite':
    with sqlite3.connect((Path(session)/'journal.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True) as db: assert_eq(db.execute('PRAGMA quick_check').fetchone()[0],'ok')
result=dict(backend=backend,cli_sha256=hexdigest(cli),stock_storage_sha256=hexdigest(storage),reference_sha256=hexdigest(ref),
            png_sha256=image_id,png_bytes=len(png),model_calls=len(rows),images_per_call=[len(x) for x in imgs],
            message_counts=list(map(len,histories)),preserved_history_prefix=True,session_id_equal=True,thread_id_equal=turns[0]['thread_id']==turns[1]['thread_id'],
            read_only_history_preserved_journal_and_png=True,read_only_history_checked_file_count=len(before_read),distinct_server_processes=True)
result["torn_tail_ignored_on_read_then_removed_only_on_write"]=True
result["original_raw_prefix_preserved"]=True
print(json.dumps(result,indent=2))
