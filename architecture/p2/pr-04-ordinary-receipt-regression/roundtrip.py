#!/usr/bin/env python3
"""Exercise a synthetic chat through three cold A/B/A native CLI processes; writes solely under --work (new directory)."""
import argparse, base64, hashlib, json, os, select, signal, sqlite3, subprocess, sys, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path
import shutil, tempfile

parser = argparse.ArgumentParser(description=__doc__)
for name in ('core-cli','source','reference-worker','storage-worker','storage-worker-middle','work'):
    parser.add_argument('--'+name,type=Path,required=True)
parser.add_argument('--backend',choices=('sqlite','jsonl'),required=True)
args=parser.parse_args()
cli, root, ref, storage, work = map(Path.resolve,(args.core_cli,args.source,args.reference_worker,args.storage_worker,args.work))
work.mkdir(mode=0o700)  # never reopen or change an existing directory
backend=args.backend
for name in ('home','project','xdg','state','data','cache','configdir','tmp'): (work/name).mkdir(mode=0o700)
env=dict(PATH=os.defpath,HOME=str(work/'home'),XDG_CONFIG_HOME=str(work/'configdir'),XDG_CACHE_HOME=str(work/'cache'),XDG_DATA_HOME=str(work/'data'),XDG_STATE_HOME=str(work/'state'),XDG_RUNTIME_DIR=str(work/'xdg'),TMPDIR=str(work/'tmp'),PYTHONDONTWRITEBYTECODE='1',RUST_LOG='warn')
fixtures=root/'crates/proteus-core/tests/fixtures'
pngfile=fixtures/'pixel.png'; model=fixtures/'process_model.py'; png=pngfile.read_bytes()
def hexdigest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
# Explicitly pin public fixture inputs and executable bytes. Local paths need
# not match the original machine. Never run a model from a user profile.
middle=args.storage_worker_middle.resolve()
expected={
  cli:'bc0fd285aff81ca5967b5619acaac9098461b42f361ab7565ffa5e3ad7f74504',
  ref:'bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f',
  storage:'203a5ec22a19ceed407fc6fa760faca01124596d65c74f3a54ef099333b8f9ac',
  middle:'c4770c472eb30fa22ad2ad67cf0df5890116993590ec4d01ee2aa18532f3f579',
  model:'2519f272ced17babb3e5e01575fae46ef9af232381ad4e7f0df7952270f1cb0e',
  pngfile:'65e026af82b2281370223745ad5c8f35f71344c0bc35d2d00b35809c81f45d8a',
  root/'examples/modules/component_runtime.py':'1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048',
}
if not __debug__: raise SystemExit('use Python without -O: assertions are the test oracle')
if len(expected)!=7 or any(hexdigest(k)!=v for k,v in expected.items()):
    raise SystemExit('fixture or executable does not match sealed inputs')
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
def physical_wal_metadata(session):
    wal=Path(session)/'journal.sqlite-wal'
    return {'present':True,'size_bytes':wal.stat().st_size,'sha256':hexdigest(wal)} if wal.exists() else {'present':False}
def journal_blobs(session):
    # SHA journal and WAL if present, plus exact content-addressed attachment; exclude mutable catalog/SHM/lease.
    path=Path(session); assert path.is_relative_to(work)
    journal=path/('journal.sqlite' if backend=='sqlite' else 'journal.jsonl')
    png_paths=list(path.rglob(image_id))
    assert journal.is_file() and len(png_paths)==1 and hexdigest(png_paths[0])==image_id
    files=[journal,*[f for f in [path/'journal.sqlite-wal',path/'journal.sqlite-journal'] if f.exists()],*png_paths]
    return {str(f.relative_to(path)):hexdigest(f) for f in files}
assert storage!=middle
def proc_id(pid):
    # stat fields after final ')' start with #3 (state); #22 is starttime.
    return (pid,int(Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]))
# Record exact ELF identity immediately before replacing wrapper process with the
# native worker. No protocol proxy; the same PID handles all stdio.
launcher=work/'record-worker-exec.py'
launcher.write_text("""import os,sys,json
from pathlib import Path
worker,receipt,*args=sys.argv[1:]
st=os.stat(worker)
with open(receipt,'a') as f: print(json.dumps(dict(pid=os.getpid(),start=Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19],dev=st.st_dev,inode=st.st_ino)),file=f)
os.execv(worker,[worker,*args])
""")
def actual_worker(receipt,chosen):
    entries=[json.loads(x) for x in receipt.read_text().splitlines()]; assert entries
    st=chosen.stat()
    assert all(e['dev']==st.st_dev and e['inode']==st.st_ino for e in entries)
    return tuple((e['pid'],e['start']) for e in entries)
def durable_records(session):
    d=Path(session); assert d.is_relative_to(work)
    if backend=='jsonl':
        b=(d/'journal.jsonl').read_bytes()
        assert b.endswith(b'\n')
        lines=b.splitlines(keepends=True)
        for line in lines: json.loads(line)
        return [hashlib.sha256(x).hexdigest() for x in lines]
    # Inspect snapshots only after the native process has shut down; SQLite
    # may create -wal/-shm even on read-only connects if opened in place.
    with tempfile.TemporaryDirectory(dir=work/'tmp') as copy:
        dst=Path(copy)
        for n in ('journal.sqlite','journal.sqlite-wal','journal.sqlite-journal'):
            if (d/n).is_file(): shutil.copyfile(d/n,dst/n)
        with sqlite3.connect((dst/'journal.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            assert db.execute('pragma quick_check').fetchall()==[('ok',)]
            return [(s,id,hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest())
                    for s,id,x in db.execute('select sequence, record_id, payload from journal order by sequence')]
session=None; turns=[]; histories=[]; process_ids=[]; worker_ids=[]; records=[]; physical_before_old=None; reads=[]
for i,chosen in enumerate((storage,middle,storage),1):
    receipt=work/f'storage-exec-{i}.jsonl'
    components['storage'].update(command=sys.executable,args=['-B',str(launcher),str(chosen),str(receipt)])
    (work/'config.json').write_text(json.dumps(config))
    with (work/f'server-{i}.log').open('w') as log:
        flags=['--new-session'] if i==1 else ['--resume-session',session]
        cmd=[str(cli),'--config',str(work/'config.json'),'--cwd',str(work/'project'),*flags,'server','http','--port','0','--ready-stdout','--token','synthetic-testing-only']
        proc=subprocess.Popen(cmd,cwd=work/'project',env=env,stdout=subprocess.PIPE,stderr=log,start_new_session=True)
        try:
            process_ids.append(proc_id(proc.pid))
            assert select.select([proc.stdout],[],[],12)[0], 'http readiness timeout'
            line=proc.stdout.readline(); assert line, 'server exited before ready; see server log'
            ready=json.loads(line); url=ready['origin']; assert url.startswith('http://127.0.0.1:')
            directory=http('/bootstrap')['session_dir']
            if i>1: assert_eq(session,directory)
            session=directory; url_history='/history?'+urllib.parse.urlencode({'session_dir':session})
            if i>1:
                before_read=journal_blobs(session)
                assert_eq(http(url_history),histories[-1]); after_read=journal_blobs(session)
                assert_eq(before_read,after_read); reads.append(len(before_read))
            if i<3:
                req=dict(id=f'turn-{i}',text='Describe this PNG' if i==1 else 'Do you still see the PNG?',session_dir=session)
                if i==1: req['images']=[dict(name='board.png',mime_type='image/png',data=base64.b64encode(png).decode())]
                result=http('/send',req); assert result['ok']; output=result['output']
                assert_eq(output['text'],'Images received: 1'); turns.append(output['metadata'])
                hist=http(url_history); assert_eq(len(hist),2*i); histories.append(hist)
            worker_ids.append(actual_worker(receipt,chosen))
            http('/shutdown',{})
        finally:
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGTERM); proc.wait(timeout=3)
        assert proc.returncode==0, ('server did not shut down normally',i,proc.returncode)
    if i==2:
        physical_before_old=journal_blobs(session); before_wal=physical_wal_metadata(session)
    records.append(durable_records(session))
assert_eq(len(set(process_ids)),3); assert all(set(worker_ids[i]).isdisjoint(worker_ids[j]) for i in range(3) for j in range(i))
assert records[0] and len(records[1])>len(records[0]); assert_eq(records[1][:len(records[0])],records[0])
assert_eq(records[2],records[1])
assert_eq(histories[1][:2],histories[0]); assert_eq(turns[0]['session_id'],turns[1]['session_id'])
rows=[json.loads(line) for line in (work/'capture.jsonl').read_text().splitlines()]; assert_eq(len(rows),2)
imgs=[[p['payload']['Image']['image'] for m in row['messages'] for p in m['parts'] if 'Image' in p['payload']] for row in rows]
assert len(imgs[0])==1; assert_eq(imgs[0],imgs[1]); assert_eq(imgs[0][0]['id'],image_id); assert_eq(Path(imgs[0][0]['path']).read_bytes(),png)
physical_after_old=journal_blobs(session)
print(json.dumps(dict(backend=backend,cli_sha256=hexdigest(cli),worker_sha256=[hexdigest(x) for x in (storage,middle,storage)],reference_sha256=hexdigest(ref),
    png_sha256=image_id,png_bytes=len(png),model_calls=len(rows),images_per_call=[len(x) for x in imgs],message_counts=[2,4,4],
    durable_records_per_stop=list(map(len,records)),v2_entries_preserved_on_append=True,final_cold_old_reopen_exact_journal_entries_and_png=True,
    byte_equal_journal_and_png_across_final_old_boot_read_shutdown=(physical_before_old==physical_after_old),
    wal_before_after_old_reopen_after_shutdown=([before_wal,physical_wal_metadata(session)] if backend=='sqlite' else None),
    changed_physical_paths_across_final_old_boot_read_shutdown=sorted(k for k in physical_before_old.keys() | physical_after_old.keys() if physical_before_old.get(k)!=physical_after_old.get(k)),
    checked_files_sha256_unchanged_during_two_history_reads=reads,
    old_new_old_recorded_exec_elf_inodes_distinct_process_identities=True, worker_exec_counts=list(map(len,worker_ids)),private_features_selected=False),sort_keys=True,indent=2))
