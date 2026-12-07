"""Exercise once the explicitly named new ignored read-only selected-startup test."""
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
test='app_server::http::tests::migrated_text::socket::paired_process::genesis_read::selected_readonly_core_imports_verified_genesis_without_a_turn'
work=Path(tempfile.mkdtemp(dir=p,prefix='runtime-')); artifacts=work/'artifacts'; artifacts.mkdir(mode=0o700); scratch=work/'tmp';scratch.mkdir(mode=0o700); home=work/'home';home.mkdir(mode=0o700)
env={'PATH':'/usr/bin:/bin','HOME':str(home),'TMPDIR':str(scratch),'PROTEUS_TEST_MIGRATED_TEXT_ARTIFACT_DIR':str(artifacts),'PROTEUS_TEST_MIGRATED_TEXT_DESCRIPTOR':c['descriptor'],'PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256':c['ordinary_state'],'PROTEUS_TEST_ORDINARY_REVISION':json.dumps(c['revision']),'PROTEUS_TEST_ORDINARY_ROWS':str(c['rows']),'PROTEUS_TEST_ORDINARY_HISTORY_SHA256':c['ordinary_history']}
listing=subprocess.run([exe,'--list','--exact',test],capture_output=True,text=True,timeout=12,env=env,cwd=work,check=True)
assert (test+': test') in listing.stdout.splitlines(),listing.stdout
start=time.monotonic(); run=subprocess.run([exe,'--exact',test,'--ignored','--nocapture','--test-threads=1'],env=env,cwd=work,capture_output=True,text=True,timeout=45); duration=time.monotonic()-start
(p/'native-test.log').write_text(run.stdout+run.stderr)
after=verify()
assert before==after
proof=artifacts/'fresh-genesis-core.json'
status={'test':test,'returncode':run.returncode,'finished_utc_epoch':time.time(),'elapsed_seconds':duration,'test_tree':(p/'witness-tree').read_text().strip(),'exe_sha256':sha(exe),'exe_bytes':exe.stat().st_size,'independent_resume_sha256':sha(resume),'marker':c['pins']['control'],'stage':c['pins']['stage'],'descriptor_sha256':c['descriptor_sha256'],'donor_files_unchanged':len(before),'stage_and_original_pins_unchanged':True, 'bound_process_fixture':False,'listener_exercised':False,'installed_cli_exercised':False,'durable_new_write_exercised':False}
ok=run.returncode==0 and ('test '+test+' ... ok') in run.stdout and '1 passed; 0 failed' in run.stdout
if ok:
 content=load(proof)
 assert content['source_revision']==c['revision'] and content['selected_revision']=={'session_seq':0,'history_revision':2} and content['messages']==c['rows'] and content['resume_etag']==c['ordinary_state'] and content['history_etag']==c['ordinary_history']
 status.update(status='passed',evidence=content,selected_snapshots=2,seed_imports=1,workflow_calls=0,model_inferences=0,attempt_methods=0,reference_fixture_exercised=False,ordinary_resume_remeasured_here=False)
else: status.update(status='failed')
(p/'native-test.json').write_text(json.dumps(status,indent=2)+'\n')
print(json.dumps(status))
if not ok:
 print((p/'native-test.log').read_text(),file=sys.stderr); sys.exit(1)
