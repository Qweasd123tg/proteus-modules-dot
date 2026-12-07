"""Synthetic P5 startup guard as seen from ordinary Core/Workflow."""
import argparse, hashlib, json, os, shutil, signal, sqlite3, subprocess, tempfile
from contextlib import closing
from pathlib import Path
from repair_copy import repair_copy
D=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
pins=dict(cli='ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52',
  stock='f3a16460d2e5441b092285c1b6855ee500243c1bb981388ff0fe022a737daf8a',
  guard='345e59b649c7bce8c4a0f4ff1447d6b52430122f24bce577afda7b75bed00eee',
  reference='2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c',
  storage='9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06')
for k in [*pins,'runtime','scratch']: p.add_argument('--'+k,type=Path,required=True)
a=p.parse_args()
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
bins={k:getattr(a,k).resolve(strict=True) for k in pins}
assert {k:sha(v) for k,v in bins.items()}==pins
assert sha(D/'witness.py')=='bb2429e1de1d9639e8f45b46a1a51756aa3fb8962fde464d7d33efd18ad8281d'
runtime=a.runtime.resolve(strict=True)
assert sha(runtime)=='1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048'
assert min(shutil.disk_usage(x).free for x in (a.scratch,'/tmp'))>2**31
mark='matrixf0e1d2c3b4a59687'
def normalized(label): return {'content':mark+' '+label,'source':'memory:fact','metadata':{'scope':'fixture'}}
def create(top,name,variant,initial=None):
    root=top/name;root.mkdir(mode=0o700);(root/'tmp').mkdir();(root/'.proteus').mkdir()
    db=root/'.proteus/memory.sqlite'
    if initial: shutil.copyfile(initial,db)
    conf={"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
     "tools":{"enabled":["remember_fact"]},"modules":{"workflow":"state_fixture","policy":"ask_write","context":"simple","session_storage":"jsonl"},
     "components":{
       "driver":{"command":"/usr/bin/python3","args":["-B",str(top/'witness.py')],"exports":{"workflow":{"state_fixture":{}}}},
       "ref":{"command":str(bins["reference"]),"exports":{"policy":{"ask_write":{}},"context":{"simple":{}},"model":{"fake":{}}}},
       "storage":{"command":str(bins["storage"]),"exports":{"session_storage":{"jsonl":{}}}},
       "memory":{"cwd":str(root),"exports":{"tool":{"sqlite_memory":{}},"context_provider":{"sqlite_memory":{}}}}},
     "module_config":{"policy":{"ask_write":{"allow":["remember_fact"],"ask_before":[]}},"model":{"fake":{"implementation":"fake"}},
        "context":{"simple":{"memory_provider":"sqlite_memory","max_search_results":0}}}}
    if variant == 'typed-probe':
        conf['components']['memory']['command']='/usr/bin/python3'
        conf['components']['memory']['args']=['-B',str(D/'initialize_problem.py')]
    else:
        conf['components']['memory']['command']=str(bins[variant])
    (root/'profile.json').write_text(json.dumps(conf))
    return root,db
def run(root,task):
    env={k:str(root) for k in ("HOME","PROTEUS_HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_DATA_HOME","XDG_STATE_HOME")}
    env.update(PATH="/usr/bin:/bin",LANG="C",TMPDIR=str(root/"tmp"))
    p=subprocess.Popen([bins['cli'],'--config',root/'profile.json','--cwd',root,'--new-session',task],
      stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,cwd=root,env=env,text=True,start_new_session=True)
    try: out,_=p.communicate(timeout=22)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL);p.wait();raise
    obs=[json.loads(l[8:]) for l in out.splitlines() if l.startswith('WITNESS ')]
    return p.returncode,obs,out
def ok(res,value):
    rc,obs,raw=res
    if isinstance(value,list):
        obs=[sorted(q,key=lambda x:x['content']) for q in obs]
    assert rc==0 and obs and all(x==value for x in obs), (rc,obs,raw[-2400:])
def case():
 with tempfile.TemporaryDirectory(prefix='fts-core-guard-',dir=a.scratch.resolve(strict=True)) as t:
    t=Path(t)
    shutil.copyfile(D/'witness.py',t/'witness.py')
    shutil.copyfile(runtime,t/'component_runtime.py')
    seed,healthy=create(t,'seed','stock')
    ok(run(seed,'store '+mark+' A'),{'write':True})
    h=sha(healthy)
    partial=t/'partial.sqlite'
    shutil.copyfile(healthy,partial)
    with closing(sqlite3.connect(partial)) as c:
        c.executescript('BEGIN; DROP TRIGGER memory_items_ai; DROP TRIGGER memory_items_ad; DROP TABLE memory_fts; COMMIT;')
    hp=sha(partial)
    root,db=create(t,'healthy-guard','guard',healthy)
    ok(run(root,mark),[normalized('A')]); assert sha(db)==h
    root,db=create(t,'partial-stock','stock',partial)
    ok(run(root,mark),[]);assert sha(db)!=hp
    emptied=db
    root,db=create(t,'partial-guard','guard',partial)
    rc,obs,out=run(root,mark)
    assert rc==1 and not obs and sha(db)==hp
    assert 'failed strict initialization' in out and 'component-v3 initialize' in out, out[-2200:]
    assert 'stop the worker and check an offline copy' not in out
    root,db=create(t,'typed-fixture','typed-probe',partial)
    probe_rc,probe_obs,probe_out=run(root,mark)
    assert probe_rc==1 and not probe_obs and sha(db)==hp
    assert 'SQLite memory index incomplete; check an offline copy.' in probe_out,probe_out[-1800:]
    assert 'child stdout closed before a frame' not in probe_out
    root,db=create(t,'empty-after-stock','guard',emptied)
    h_empty=sha(db);ok(run(root,mark),[]);assert sha(db)==h_empty
    repaired=t/'repaired.sqlite';assert repair_copy(partial,repaired)=='repaired-copy'
    root,db=create(t,'repaired-guard','guard',repaired)
    ok(run(root,mark),[normalized('A')])
    ok(run(root,'store '+mark+' B'),{'write':True})
    ok(run(root,mark),[normalized('A'),normalized('B')])
    assert sha(healthy)==h and sha(partial)==hp
    return {'native_core_processes':9,'synthetic_ipc_problem_label_reaches_core':True,'healthy_recall_db_unchanged':True,'stock_partial_recreates_empty_index':True,
      'guard_partial_fails_without_db_change':True,'core_does_not_show_worker_repair_guidance':True,'guard_partial_core_exit':rc,'complete_empty_catalog_not_detected':True,
      'repaired_guard_recalls_original_then_new_fact':True,'seed_and_partial_bytes_unchanged':True}
result=[case(),case()]
assert result[0]==result[1]
print(json.dumps({'core':pins['cli'],'guard_worker':pins['guard'],'stock_worker':pins['stock'],'identical_pairs':2,'checks':result[0]},indent=2))
