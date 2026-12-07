#!/usr/bin/env python3
"""Use only fresh temporary roots; no changes to existing Proteus profiles."""
import argparse, hashlib, json, pathlib, shutil, subprocess, tempfile

p=argparse.ArgumentParser(description=__doc__)
for name in ('core-source','cli','reference','storage','counter','scratch'):
    p.add_argument('--'+name, required=True, type=pathlib.Path)
opts=p.parse_args()
d=pathlib.Path(__file__).resolve().parent
c=opts.core_source.resolve(strict=True)
cli,ref,store,counter=[path.resolve(strict=True) for path in (opts.cli,opts.reference,opts.storage,opts.counter)]
def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data,'sha256').hexdigest()

known={cli:'0ea1b4a50090b5fea3d26d9f3e377508d874bf3496194df178431f1876c44433',
 ref:'2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c',
 store:'40374f06931e9e40d13928d7b974e2247152281a53f92e83a02ced4727237c6c',
 counter:'ba192077c19e5fa12a70655374a24a4bb982f9424068cda8b01347ac78db2270'}
policy=c/'crates/proteus-core/tests/fixtures/process_allow_all_policy.py'
schema=c/'examples/modules/component_runtime.py'
assert digest(policy)=='a8d76bbd98c85930aa4794382ce8c5e5fc23eaf77fdc26fd9d3f012583472407'
assert digest(schema)=='1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048'
def config(folder, wf, policy, owner, mount):
 return dict(active_provider='fake',providers={'fake':{'provider':'fake','model':'fake-tool-model'}},
  tools={'enabled':['counter_read','counter_bump']},
  modules={'workflow':'state_fixture','policy':'fixture_allow_all','session_storage':'jsonl'},
  components={
    'runner':{'command':'python3','args':['-B',str(wf)],'exports':{'workflow':{'state_fixture':{}}}},
    'policy':{'command':'python3','args':['-B',str(policy)],'exports':{'policy':{'fixture_allow_all':{}}}},
    'counter':{'command':str(counter),'cwd':str(mount),'exports':{'tool':{'example.counter':{}}}},
    'test-model':{'command':str(ref),'exports':{'model':{'fake':{}}}},
    'test-session-storage':{'command':str(store),'exports':{'session_storage':{'jsonl':{}}}},
  },
  module_config={'tool':{'example.counter':{'owner':owner}},'model':{'fake':{'implementation':'fake'}}})
with tempfile.TemporaryDirectory(prefix='proteus-counter-app-',dir=opts.scratch.resolve(strict=True)) as h:
 assert all(digest(path)==want for path,want in known.items())
 t=pathlib.Path(h); fx=t/'crates/proteus-core/tests/fixtures';fx.mkdir(parents=True)
 e=t/'examples/modules';e.mkdir(parents=True)
 shutil.copyfile(schema,e/schema.name)
 pol=fx/policy.name;shutil.copyfile(policy,pol)
 wf=e/'fixture-workflow.py';shutil.copyfile(d/wf.name,wf)
 alpha=t/'alpha';beta=t/'beta';alpha.mkdir();beta.mkdir()
 astate=alpha/'tool-state';bstate=beta/'tool-state';astate.mkdir();bstate.mkdir()
 results={}
 def run(label,scope,owner,mount,task,expect):
  cp=scope/'app.json';cp.write_text(json.dumps(config(scope,wf,pol,owner,mount)))
  env=dict(PATH='/usr/bin:/bin',LANG='C',**{n:str(scope) for n in ['HOME','TMPDIR','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_DATA_HOME','PROTEUS_HOME']})
  cmd=[str(cli),'--config',str(cp),'--cwd',str(scope),'--new-session',task]
  proc=subprocess.run(cmd,env=env,cwd=scope,stdin=subprocess.DEVNULL,
                      capture_output=True,text=True,timeout=25,check=True)
  log=proc.stdout
  vals=[json.loads(line.split('COUNTER ',1)[1]) for line in log.splitlines() if line.startswith('COUNTER ')]
  assert vals and all(v==expect for v in vals),(vals,log)
  results[label]=expect
 run('alpha-new',alpha,'alpha',astate,'apply first synthetic change',{'revision':1,'value':5})
 run('beta-new',beta,'beta',bstate,'apply second synthetic change',{'revision':1,'value':9})
 run('alpha-cold',alpha,'alpha',astate,'read synthetic counter',{'revision':1,'value':5})
 run('beta-cold',beta,'beta',bstate,'read synthetic counter',{'revision':1,'value':9})
 run('alpha-retry',alpha,'alpha',astate,'apply first synthetic change',{'revision':1,'value':5})
 run('alpha-stale',alpha,'alpha',astate,'apply stale synthetic change',{'error':'revision conflict'})
 run('owner-mismatch',alpha,'beta',astate,'read synthetic counter',{'error':'wrong state owner'})
 assert (astate/'counter-v1.sqlite').is_file() and (bstate/'counter-v1.sqlite').is_file()
 assert not (alpha/'counter-v1.sqlite').exists() and not (beta/'counter-v1.sqlite').exists()
 print(json.dumps(results,indent=2))
