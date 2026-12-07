"""Exercise exactly one ordinary-dispatch route on a synthetic disposable selected carrier."""
from pathlib import Path
from hashlib import file_digest
import json,os,subprocess,sys,time,tempfile
os.umask(0o077)
p=Path(__file__).resolve().parent
def sha(f):
 with Path(f).open('rb') as stream: return file_digest(stream,'sha256').hexdigest()
def load(f): return json.loads(Path(f).read_text())
path,pin=(p/'private-fixture.ref').read_text().strip().split('\t')
ctx=Path(path)
assert sha(ctx)==pin=='e0d6b21a169d0d5087022c9011bc12dd3ac4e12444672100ef6050469029c225'
c=load(ctx); src=p.parent/'pr11ae-capture/donor-1'
resume=src/'resume-receipt.json'
assert sha(resume)=='fff0cf51666a03839d9bfde2dd5d0e3f6b497110adfffb2229918779d9496824'
stock=load(resume)
assert (stock['history_etag'],stock['storage_value_etag'],stock['revision'],stock['rows'])==(c['ordinary_history'],c['ordinary_state'],c['revision'],c['rows'])
end=load(p/'build-end.json')
assert end['exit']==0 and end['min_free']>=2*1024**3
def verify():
 assert sha(c['descriptor'])==c['descriptor_sha256']
 for k,pin in c['pins'].items():
  orig=Path(c['originals'][k]); copy=Path(c['inputs'][k])
  assert sha(orig)==sha(copy)==pin and not orig.samefile(copy)
  assert copy.stat().st_mode & 0o222 == 0
 inpdir=Path(c['inputs']['stage']).parent
 assert sorted(x.name for x in inpdir.iterdir())==['marker.json','pr10g-stage','receipt.json','staged.sqlite']
 return {str(x.relative_to(src)):sha(x) for x in src.rglob('*') if x.is_file()}
before=verify()
bins=[Path(r['executable']) for r in map(json.loads,(p/'native-build.jsonl').read_text().splitlines()) if r.get('executable') and r['target']['name']=='proteus_core' and r['profile']['test']]
assert len(bins)==1; exe=bins[0]
test='app_server::http::tests::migrated_text::socket::paired_process::genesis_first_send::first_ordinary_send_advances_the_fresh_selected_genesis'
work=Path(tempfile.mkdtemp(dir=p,prefix='runtime-')); artifacts=work/'artifacts'; artifacts.mkdir(mode=0o700); scratch=work/'tmp';scratch.mkdir(mode=0o700); home=work/'home';home.mkdir(mode=0o700)
env={'PATH':'/usr/bin:/bin','HOME':str(home),'TMPDIR':str(scratch),'PROTEUS_TEST_MIGRATED_TEXT_ARTIFACT_DIR':str(artifacts),'PROTEUS_TEST_MIGRATED_TEXT_DESCRIPTOR':c['descriptor'],'PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256':c['ordinary_state'],'PROTEUS_TEST_ORDINARY_REVISION':json.dumps(c['revision']),'PROTEUS_TEST_ORDINARY_ROWS':str(c['rows']),'PROTEUS_TEST_ORDINARY_HISTORY_SHA256':c['ordinary_history']}
r=p.parent
ref_receipt=r/'pr11ah-reference/reference-build-receipt.json'; ref=load(ref_receipt)
private=r/'modules-build/target-private/debug/proteus-session-storage-module'
ordinary=r/'modules-build/target-ordinary/debug/proteus-session-storage-module'
refbin=Path(ref['executable'])
assert ref['status']==0 and ref['early_stop'] is None and ref['version']=='proteus-reference-module 0.1.0-alpha.3'
assert ref['preflight_sha256']=='2ae7af9f565cad67e09c029c9b939ed4dc8ba224d13a704a76c6e6e6fdcb5ef0'
assert refbin==(r/'pr11ah-reference/target/debug/proteus-reference-module').resolve() and sha(refbin)==ref['sha256']
assert ref['sha256']=='2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c'
private_pin='a3a3f23388a87adafcfcbfe0e06c8aafb99e5531f62a6cef75c6a1c7bcd39cd5'
ordinary_pin='9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199'
assert sha(private)==private_pin and sha(ordinary)==ordinary_pin
env.update(PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER=str(private),PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER_SHA256=private_pin,
           PROTEUS_TEST_REFERENCE_MODULE=str(refbin),PROTEUS_TEST_SESSION_STORAGE_MODULE=str(ordinary))
listing=subprocess.run([exe,'--list','--exact',test],capture_output=True,text=True,timeout=12,env=env,cwd=work,check=True)
assert (test+': test') in listing.stdout.splitlines(),listing.stdout
start=time.monotonic(); run=subprocess.run([exe,'--exact',test,'--ignored','--nocapture','--test-threads=1'],env=env,cwd=work,capture_output=True,text=True,timeout=45); duration=time.monotonic()-start
(p/'native-test.log').write_text(run.stdout+run.stderr)
after=verify()
assert before==after
proof=artifacts/'fresh-genesis-first-send.json'
evidence=load(proof) if proof.is_file() else None
ok=run.returncode==0 and ('test '+test+' ... ok') in run.stdout and '1 passed; 0 failed' in run.stdout and evidence is not None
if ok:
 assert evidence['initial_revision']=={'session_seq':0,'history_revision':2} and evidence['final_revision']=={'session_seq':1,'history_revision':3}
 assert evidence['source_revision']==c['revision'] and evidence['source_history_sha256']==c['ordinary_history'] and evidence['source_state_sha256']==c['ordinary_state']
 assert len(evidence['messages'])==4
status=dict(test=test,returncode=run.returncode,finished_utc_epoch=time.time(),elapsed_seconds=duration,test_tree=(p/'witness-tree').read_text().strip(),
            exe_sha256=sha(exe),exe_bytes=exe.stat().st_size,independent_resume_sha256=sha(resume),marker=c['pins']['control'],stage=c['pins']['stage'],
            descriptor_sha256=c['descriptor_sha256'],donor_files_unchanged=len(before),stage_and_original_pins_unchanged=True,reference_elf_sha256=sha(refbin),
            private_worker_sha256=sha(private),unselected_ordinary_worker_sha256=sha(ordinary),reference_version=ref['version'],reference_build_receipt_sha256=sha(ref_receipt),
            listener_exercised=False,installed_cli_exercised=False,external_model_called=False,scope='one in-process ordinary /send dispatcher, selected worker and reference fixture on synthetic data',
            expectation='first post-migration ordinary /send',status='passed' if ok else 'failed')
if ok: status.update(ordinary_send_count=1,receipt=str(proof),receipt_sha256=sha(proof),destination=str(artifacts/'destination'),
                     destination_files={str(f.relative_to(artifacts/'destination')):sha(f) for f in (artifacts/'destination').rglob('*') if f.is_file()},
                     initial_revision=evidence['initial_revision'],final_revision=evidence['final_revision'],final_history_sha256=evidence['final_history_sha256'])
(p/'native-test.json').write_text(json.dumps(status,indent=2)+'\n')
print(json.dumps(status))
if not ok:
 print((p/'native-test.log').read_text(),file=sys.stderr); sys.exit(1)
