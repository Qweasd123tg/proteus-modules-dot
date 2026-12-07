#!/usr/bin/env python3
"""Synthetic P7 workflow order experiment. Does not install or change profiles."""
import argparse, hashlib, json, pathlib, shutil, subprocess, tempfile

p=argparse.ArgumentParser(description=__doc__)
for item in ('core-source','cli','reference','storage','scratch'):
    p.add_argument('--'+item, required=True, type=pathlib.Path)
opts=p.parse_args()
checked={opts.cli.resolve(strict=True):'0ea1b4a50090b5fea3d26d9f3e377508d874bf3496194df178431f1876c44433',
 opts.reference.resolve(strict=True):'2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c',
 opts.storage.resolve(strict=True):'40374f06931e9e40d13928d7b974e2247152281a53f92e83a02ced4727237c6c'}
cli, ref, store = checked
c=opts.core_source.resolve(strict=True)
d=pathlib.Path(__file__).resolve().parent
src=d/'scheduling_order.py'
work=c/'crates/proteus-core/tests/fixtures/process_allow_all_policy.py'
schema=c/'examples/modules/component_runtime.py'
def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data,'sha256').hexdigest()
assert all(digest(path)==sha for path,sha in checked.items())
assert digest(src)=='189109d40c1a6c225582d23b7862a3ac22e73ff513cb66cfa86c7d4e0935b5f7'
assert digest(work)=='a8d76bbd98c85930aa4794382ce8c5e5fc23eaf77fdc26fd9d3f012583472407'
assert digest(schema)=='1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048'

def config(worker,policy,selected,workdir,leaf=None):
 modules={'workflow':selected, 'policy':'fixture_allow_all', 'session_storage':'jsonl'}
 components={'probe':{'command':'python3','args':['-B',str(worker)],'exports':{'workflow':{v:{} for v in (['ab','ba'] if leaf else ['leaf'])}}},
 'policy':{'command':'python3','args':['-B',str(policy)],'exports':{'policy':{'fixture_allow_all':{}}}},
 'test-model':{'command':str(ref),'exports':{'model':{'fake':{}}}},
 'test-session-storage':{'command':str(store),'exports':{'session_storage':{'jsonl':{}}}}}
 x=dict(active_provider='fake',providers={'fake':{'provider':'fake','model':'fake-tool-model'}},modules=modules,
  components=components,module_config={'model':{'fake':{'implementation':'fake'}}},
  agent_control={'binary':str(cli),'max_depth':2,'max_idle_processes':0})
 if leaf:x['agent_control']['roles']=[{'name':'leaf','description':'closed synthetic task','config':str(leaf),'timeout_ms':20000}]
 return x
with tempfile.TemporaryDirectory(prefix='proteus-order-',dir=opts.scratch.resolve(strict=True)) as h:
 t=pathlib.Path(h)
 fixtures=t/'crates/proteus-core/tests/fixtures';fixtures.mkdir(parents=True)
 exp=t/'examples/modules';exp.mkdir(parents=True)
 shutil.copyfile(schema,exp/schema.name)
 worker=fixtures/src.name;policy=fixtures/work.name
 shutil.copyfile(src,worker);shutil.copyfile(work,policy)
 out={}
 for selected,keys in [('ab', ['A','B']),('ba',['B','A'])]:
  q=t/selected;q.mkdir(mode=0o700)
  env=dict(PATH='/usr/bin:/bin',LANG='C',**{n:str(q) for n in ['HOME','TMPDIR','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_DATA_HOME','PROTEUS_HOME']})
  child=q/'leaf.json';child.write_text(json.dumps(config(worker,policy,'leaf',q)))
  parent=q/'driver.json';parent.write_text(json.dumps(config(worker,policy,selected,q,child)))
  cmd=[str(cli),'--config',str(parent),'--cwd',str(q),'--new-session','run closed pair']
  result=subprocess.run(cmd,env=env,cwd=q,stdin=subprocess.DEVNULL,
                        capture_output=True,text=True,timeout=45,check=True)
  assert 'A=3,B=7' in result.stdout,result.stdout[-5000:]
  trace=q/'fixture-order.jsonl'
  rows=[json.loads(x) for x in trace.read_text().splitlines()]
  assert [r['key'] for r in rows]==keys and len({r['core_pid'] for r in rows})==2,rows
  out[selected]=dict(summary='A=3,B=7',actual_order=keys,separate_child_processes=True)
 print(json.dumps(out,indent=2))
