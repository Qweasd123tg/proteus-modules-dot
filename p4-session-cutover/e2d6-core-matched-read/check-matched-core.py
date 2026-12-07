"""Only verify the already-created, disposable native Modules fixtures."""
from pathlib import Path
import argparse, fcntl, hashlib, json, os, runpy
TEST='app_server::startup::saved_owner::e2d6_native::read_matched_anchored_first'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def helper(path,pin):
 assert sha(path)==pin
 return runpy.run_path(str(path))
p=argparse.ArgumentParser()
for x in ('stand','worker-check','e0b','e2d3','case-parent'):
 p.add_argument('--'+x,type=Path,required=True)
a=p.parse_args();s=a.stand.resolve(strict=True);base=a.case_parent.resolve(strict=True)
assert base.parent==Path('/tmp') and base.name.startswith('e2d6-matched-read-')
w=helper(a.worker_check,'6fa9fc510fdc93f250a3c8d7039d4070208bd9adcb46c0de91f6a3343d61a426')
h=helper(a.e0b,w['E0B']);d=helper(a.e2d3,w['E2D3'])
info={k:json.loads((s/f'{k}.json').read_text()) for k in ('core','worker')}
for q in info.values():assert q['exit']==0 and sha(Path(q['path']))==q['sha256']
core=info['core']['path'];worker=info['worker']['path']
cases={}
with (s.parent/'native.lock').open('rb') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 for backend in ('jsonl','sqlite'):
  b=base/backend
  case=json.loads((b/'case.json').read_text())
  gold=json.loads((b/'oracle.json').read_text())
  init=case['init']
  cfg=Path(init['profile']['path']).read_text()
  roots,slots=w['inspect_roots'](d,case,b/'producer'/'tmp',backend,cfg,init['profile']['effective_sha256'])
  _,expect,phys=w['expected_response'](d,case,gold,roots,slots)
  pid={slots['retired'].parent/('.'+slots['retired'].name+'.write.lock')}
  shm=phys/'conversation.sqlite-shm'
  before=d['observe'](roots,pid,shm)
  cwd,env=h['env_of'](b,'core-reader')
  env.update(PROTEUS_E2B_WORKER_ELF=worker,PROTEUS_E2B_WORKER_CWD=str(b/'matched-worker'),
             PROTEUS_E2D6_CASE_ROOT=str(b/'producer'/'tmp'),
             PROTEUS_E2D6_CASE_JSON=w['canon'](case).decode())
  actual=h['libtest'](core,TEST,cwd,env,['E2D6_CORE_READ'])
  reply=json.loads(actual['E2D6_CORE_READ'])
  assert w['canon'](reply)==w['canon'](expect),'Core reply differs from independent complete reply'
  delta=d['unchanged'](before,d['observe'](roots,pid,shm),pid,shm)
  assert not list((b/'matched-worker').iterdir())
  cases[backend]=dict(native_core_reads=1,whole_reply_matches=True,**delta)
print(json.dumps(dict(scope='native Core fixture exercised non-test matched reader and non-test Modules worker; no startup/HTTP/Desktop',
                      core_sha256=info['core']['sha256'],worker_sha256=info['worker']['sha256'],cases=cases)))
