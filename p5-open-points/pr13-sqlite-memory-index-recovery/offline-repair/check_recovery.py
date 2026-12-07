"""Repeatable P5 acceptance for the offline prototype, only on exact synthetic input."""
import argparse
from contextlib import closing
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sqlite3
import subprocess

p=argparse.ArgumentParser(description=__doc__)
for key in ("baseline-run","cli","scratch"):
    p.add_argument("--"+key,type=Path,required=True)
arg=p.parse_args()
if not __debug__: raise RuntimeError("run without -O")
base=arg.baseline_run.resolve(strict=True)
root=arg.scratch.resolve(strict=True)
assert root.is_dir() and not any(root.iterdir())
def floor():
    assert min(shutil.disk_usage(x).free for x in (root,"/tmp"))>=2*1024**3
floor()
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
spec=importlib.util.spec_from_file_location("repair_copy",Path(__file__).with_name("repair_copy.py"))
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
pins=dict(cli="ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
    memory="f3a16460d2e5441b092285c1b6855ee500243c1bb981388ff0fe022a737daf8a",
    ref="2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    storage="9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    witness="bb2429e1de1d9639e8f45b46a1a51756aa3fb8962fde464d7d33efd18ad8281d",
    runtime="1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048")
# Only reuse the paths to pins from the adjacent prior synthetic witness. Do not
# launch a supplied profile or inherit its arguments, exports or configuration.
cfg=json.loads((base/"healthy"/"profile.json").read_text())
paths={key:Path(cfg["components"][key]["command"]).resolve(strict=True) for key in ("memory","ref","storage")}
paths.update(cli=arg.cli.resolve(strict=True),witness=base/"witness.py",runtime=base/"component_runtime.py")
for k,h in pins.items(): assert sha(paths[k])==h,k
for k in ("witness","runtime"): shutil.copyfile(paths[k],root/paths[k].name)
mark="matrixf0e1d2c3b4a59687"
def lookup(c):
    return c.execute("SELECT rowid FROM memory_fts WHERE memory_fts MATCH ? ORDER BY rowid",(mark,)).fetchall()
def raw(c):
    return c.execute("SELECT id,kind,content,metadata,created_at FROM memory_items ORDER BY id").fetchall()
def open_ro(path):
    return closing(sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro",uri=True))
def copy_input(label):
    src=base/label/".proteus"/"memory.sqlite"
    assert not any(src.parent.glob("memory.sqlite-*"))
    new=root/(label+".sqlite")
    shutil.copyfile(src,new)
    with open_ro(new) as c:
        facts=raw(c)
        assert len(facts)==1 and facts[0][0:4]==(1,"fact",mark+" A",'{"scope":"fixture"}')
        assert lookup(c)==([(1,)] if label=="healthy" else [])
    return new
healthy,stale=copy_input("healthy"),copy_input("missing-fts")
before={p.name:sha(p) for p in (healthy,stale)}
def repaired(input_,output):
    assert m.repair_copy(input_,output)=="repaired-copy"
    with open_ro(input_) as a, open_ro(output) as b:
        m.same_rows(a,b)
        assert lookup(b)==[(1,)]
def no_output(file):
    output=root/"no-output.sqlite"
    h=sha(file)
    assert m.repair_copy(file,output)=="healthy-no-output"
    assert sha(file)==h and not output.exists()
no_output(healthy)
fresh=root/"recovered.sqlite"
repaired(stale,fresh)
no_output(fresh)
stripped=root/"stripped.sqlite"
shutil.copyfile(healthy,stripped)
with closing(sqlite3.connect(stripped)) as c:
    c.executescript("BEGIN; DROP TRIGGER memory_items_ai; DROP TRIGGER memory_items_ad; DROP TABLE memory_fts; COMMIT;")
repaired(stripped,root/"rebuilt-from-missing.sqlite")
def unknown(label,ddl):
    src=root/(label+".sqlite"); out=root/(label+"-new.sqlite")
    shutil.copyfile(healthy,src)
    with closing(sqlite3.connect(src)) as c: c.executescript(ddl)
    digest=sha(src)
    try: m.repair_copy(src,out)
    except m.Unsupported: pass
    else: raise AssertionError(label)
    assert digest==sha(src) and not out.exists()
unknown("new-version","PRAGMA user_version=1")
unknown("extra-fact-column","ALTER TABLE memory_items ADD COLUMN future TEXT")
unknown("unfamiliar-trigger","CREATE TRIGGER future AFTER UPDATE ON memory_items BEGIN SELECT 1; END;")
existing=root/"already-exists.sqlite"; existing.write_bytes(b"do not overwrite")
try: m.repair_copy(stale,existing)
except FileExistsError: pass
else: raise AssertionError("overwrote existing output")
assert existing.read_bytes()==b"do not overwrite"

# Inject a test-only failure after real FTS rebuild and before final acceptance.
class Injection(Exception): pass
class InjectAfterRebuild(sqlite3.Connection):
    injected=False
    rebuilt=False
    def execute(self,sql,*rest):
        if sql == m.INTEGRITY and self.rebuilt:
            assert lookup(self)==[(1,)]
            self.injected=True
            raise Injection()
        result=super().execute(sql,*rest)
        if sql==m.REBUILD: self.rebuilt=True
        return result
rollback=root/"rollback.sqlite"
shutil.copyfile(stripped,rollback)
with closing(sqlite3.connect(rollback,isolation_level=None,factory=InjectAfterRebuild)) as c:
    before_catalog=m.catalog(c); before_facts=raw(c)
    try: m.clone_in_transaction(c)
    except Injection: pass
    else: raise AssertionError("no test interruption")
    assert c.injected and not c.in_transaction
with open_ro(rollback) as c: assert m.catalog(c)==before_catalog and raw(c)==before_facts
assert not any(root.glob(".fts-recovery-*"))

# Fresh stock Core/worker for each actual store/recall.
def make_profile(label,input_):
    spot=root/label; spot.mkdir(); (spot/"tmp").mkdir(); (spot/".proteus").mkdir()
    shutil.copyfile(input_,spot/".proteus"/"memory.sqlite")
    profile={"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
        "tools":{"enabled":["remember_fact"]},"modules":{"workflow":"state_fixture","policy":"ask_write",
        "context":"simple","session_storage":"jsonl"},"components":{
        "driver":{"command":"/usr/bin/python3","args":["-B",str(root/"witness.py")],"exports":{"workflow":{"state_fixture":{}}}},
        "ref":{"command":str(paths["ref"]),"exports":{"policy":{"ask_write":{}},"context":{"simple":{}},"model":{"fake":{}}}},
        "storage":{"command":str(paths["storage"]),"exports":{"session_storage":{"jsonl":{}}}},
        "memory":{"command":str(paths["memory"]),"cwd":str(spot),"exports":{"tool":{"sqlite_memory":{}},"context_provider":{"sqlite_memory":{}}}}},
        "module_config":{"policy":{"ask_write":{"allow":["remember_fact"],"ask_before":[]}},
        "model":{"fake":{"implementation":"fake"}},"context":{"simple":{"memory_provider":"sqlite_memory","max_search_results":0}}}}
    (spot/"profile.json").write_text(json.dumps(profile)+"\n")
    return spot
source=make_profile("not-repaired",stale); target=make_profile("repaired",fresh)
runs=[]
def limited():
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
def run(label,spot,task,expect):
    env=dict(PATH="/usr/bin:/bin",LANG="C",TMPDIR=str(spot/"tmp"),**{k:str(spot) for k in (
        "HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","XDG_DATA_HOME","PROTEUS_HOME")})
    log=root/(label+".log"); floor()
    with log.open("wb") as f:
        proc=subprocess.Popen([str(paths["cli"]),"--config",str(spot/"profile.json"),"--cwd",str(spot),
                "--new-session",task],stdout=f,stderr=f,stdin=subprocess.DEVNULL,cwd=spot,
                env=env,start_new_session=True,preexec_fn=limited)
        try: proc.wait(timeout=22)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL); proc.wait(); raise
    out=log.read_text()
    obs=[json.loads(x[8:]) for x in out.splitlines() if x.startswith("WITNESS ")]
    def canon(x): return sorted(x,key=lambda r:r["content"]) if isinstance(x,list) else x
    assert proc.returncode==0 and obs and all(canon(o)==canon(expect) for o in obs),(label,out[-1200:])
    runs.append({"case":label,"exit":proc.returncode,"observed":canon(obs[0])})
def row(s): return {"content":mark+" "+s,"source":"memory:fact","metadata":{"scope":"fixture"}}
run("old-copy-still-misses",source,mark,[])
run("repaired-cold-recall",target,mark,[row("A")])
run("repaired-normal-write",target,"store "+mark+" B",{"write":True})
run("repaired-cold-reopen-both",target,mark,[row("A"),row("B")])
assert before=={p.name:sha(p) for p in (healthy,stale)}
assert sha(source/".proteus"/"memory.sqlite")==before[stale.name]
with open_ro(healthy) as a,open_ro(target/".proteus"/"memory.sqlite") as b:
    assert raw(a)==raw(b)[:1] and len(raw(b))==2 and lookup(b)==[(1,),(2,)]
report={"sqlite":sqlite3.sqlite_version,"core_tree":"b657aa95ab8ef9e92f8a7f65aa19925a17960733",
    "worker_tree":"514a470985cd13473e3a8b7d5d915c087f1f8f01","sha256":pins,
    "verified":["healthy-no-output","structurally-complete-empty-index-recovered","recovered-no-output-on-repeat",
       "absent-table-and-both-triggers-recovered","unknown-version-no-output","unknown-fact-layout-no-output",
       "unknown-trigger-no-output","existing-destination-not-overwritten","injected-failure-after-rebuild-rolls-back",
       "source-copies-byte-identical","normal-write-retains-original-row-and-indexes-second-fact"],"native_runs":runs}
(root/"result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
