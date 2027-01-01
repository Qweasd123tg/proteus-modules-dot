#!/usr/bin/env python3
"""Catalog phase: separate exact resolver and serial System/Counting links."""
import hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
COMMON="ec47dd0b793bde9f517663c0f595ed4e98e540cd79e6ddebc995816333a6225a"
with (HERE/"catalog_common.py").open("rb")as f:assert hashlib.file_digest(f,"sha256").hexdigest()==COMMON
assert not (HERE/"__pycache__").exists()
sys.dont_write_bytecode=True
import catalog_common as c
assert Path(c.__file__).resolve()==HERE/"catalog_common.py"
M=c.M
PIN_SHA="4f4d7f5a52cc584967263b11c5b03d55184ac17ad0b18cbe5e47015cd596469d"
PLAN_SHA="8fab6216461b0c4bb77792b19dc39d8f9270a22eb1be55aef00dbd875eb64dfc"

def tool_proof(tool,env):
 tool=Path(tool).resolve()
 rustc=tool/"rustc";cargo=tool/"cargo"
 assert rustc.is_file()and cargo.is_file()and not rustc.is_symlink()and not cargo.is_symlink()
 rv=subprocess.check_output([rustc,"-vV"],env=env,text=True,timeout=10)
 cv=subprocess.check_output([cargo,"-vV"],env=env,text=True,timeout=10)
 assert "release: 1.100.1\n"in rv and "commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf\n"in rv and "host: x86_64-unknown-linux-gnu\n"in rv
 assert cv.startswith("cargo 1.100.1 ")and "commit-hash: 3acc79c0c841844675bc53a605922dbfc441e750\n"in cv
 return {"path":str(tool),"rustc":{"version":rv,"bytes":rustc.stat().st_size,"sha256":c.sha(rustc)},
         "cargo":{"version":cv,"bytes":cargo.stat().st_size,"sha256":c.sha(cargo)}}

def verify_inputs(materialization_sha):
 assert c.sha(HERE/"archive-pins.json")==PIN_SHA and c.sha(HERE/"bench-plan.json")==PLAN_SHA
 return c.verify_stage(HERE,materialization_sha)

def logs(names,cap):
 sup=c.supervision()
 return {n:sup.evidence(HERE/n,cap)for n in names if (HERE/n).is_file()}

def checked_logset(receipt):
 for n,v in receipt["logs"].items():
  assert not v["oversized"]and v["sha256"]is not None
  c.check(HERE/n,v)

def call(name,argv,env,minima,records,seconds=180,cap=16*M):
 out=HERE/(name+".stdout");err=HERE/(name+".stderr")
 with out.open("xb")as a,err.open("xb")as b:
  rec=c.controlled(argv,HERE,env,a,b,seconds,cap,64*M,minima)
 rec["name"]=name
 records.append(rec)
 assert rec["exit"]==0 and rec["stop"]is None,rec

def target_prelude():
 target=HERE/"target"
 if not target.exists():return {}
 assert target.is_dir()and not target.is_symlink()
 files={}
 for p in target.iterdir():
  assert p.name in (".rustc_info.json","CACHEDIR.TAG")and p.is_file()and not p.is_symlink(),p
  files[p.name]={"bytes":p.stat().st_size,"sha256":c.sha(p,2*M)}
 return files

def resolve(materialization_sha,tool,cpu):
 materialization,pins=verify_inputs(materialization_sha);c.no_competitors()
 for n in ("Cargo.lock","target","cargo-home","home","tmp","resolver-receipt.json","lock.stdout","lock.stderr","metadata.stdout","metadata.stderr","metadata.json","tree.stdout","tree.stderr","tree.log"):
  assert not (HERE/n).exists(),n
 initial=c.gate(HERE,True);minima={k:initial[k]for k in ("workspace","tmp","mem")};records=[];start=time.monotonic()
 for n in ("cargo-home","home","tmp"):(HERE/n).mkdir(mode=0o700)
 env=c.private_env(HERE,tool)
 receipt={"state":"incomplete","base":c.BASE,"product_sha256":c.PRODUCT,"materialization_sha256":materialization_sha,
          "guard_sha256":c.sha(Path(__file__)),"pins_sha256":PIN_SHA,"plan_sha256":PLAN_SHA,"cpu":cpu,
          "initial":initial,"records":records}
 c.install_signals()
 try:
  proof=tool_proof(tool,env);receipt["toolchain"]=proof
  cargo=Path(proof["path"])/"cargo";prefix=["/usr/bin/taskset","-c",str(cpu),str(cargo)]
  call("lock",prefix+["generate-lockfile","--offline"],env,minima,records,120,2*M)
  lock=c.prove_lock(HERE,pins);receipt["lock"]=lock
  call("metadata",prefix+["metadata","--locked","--offline","--format-version","1","--filter-platform",pins["target"]],env,minima,records,120,16*M)
  c.put(HERE/"metadata.json",(HERE/"metadata.stdout").read_bytes())
  call("tree",prefix+["tree","--locked","--offline","--target",pins["target"],"--edges","normal,build","--prefix","none","--no-dedupe","--format","{p}|{f}"],env,minima,records,120,2*M)
  c.put(HERE/"tree.log",(HERE/"tree.stdout").read_bytes())
  assert c.prove_lock(HERE,pins)==lock
  _,_,meta=c.metadata(HERE,pins);tree=c.effective_tree(HERE)
  expected_tree,expected_meta=c.expected_features(pins)
  receipt["metadata_features"]=meta;receipt["effective_tree"]=tree
  assert meta==expected_meta,("metadata feature graph differs",meta,expected_meta)
  assert tree==expected_tree,("effective tree differs",tree,expected_tree)
  receipt["target_prelude"]=target_prelude()
  verify_inputs(materialization_sha);c.accumulate(minima,c.gate(HERE))
  receipt["state"]="RESOLVER_COMPLETE"
 except BaseException as e:
  receipt["failure"]=repr(e)[:4096];raise
 finally:
  receipt.update(minimum_resources=minima,elapsed_s=time.monotonic()-start,
       logs=logs(("lock.stdout","lock.stderr","metadata.stdout","metadata.stderr","metadata.json","tree.stdout","tree.stderr","tree.log"),16*M))
  c.save(HERE/"resolver-receipt.json",receipt)
 print("RESOLVER_DONE",c.sha(HERE/"resolver-receipt.json"),receipt["lock"]["sha256"])

def verify_resolver(materialization_sha,resolver_sha):
 materialization,pins=verify_inputs(materialization_sha)
 path=HERE/"resolver-receipt.json";assert c.sha(path,4*M)==resolver_sha
 r=json.loads(path.read_text())
 assert r["state"]=="RESOLVER_COMPLETE"and r["base"]==c.BASE and r["product_sha256"]==c.PRODUCT
 assert r["materialization_sha256"]==materialization_sha and r["guard_sha256"]==c.sha(Path(__file__))
 assert r["pins_sha256"]==PIN_SHA and r["plan_sha256"]==PLAN_SHA
 assert [(v["name"],v["exit"],v["stop"])for v in r["records"]]==[("lock",0,None),("metadata",0,None),("tree",0,None)]
 checked_logset(r)
 assert (HERE/"metadata.stdout").read_bytes()==(HERE/"metadata.json").read_bytes()
 assert (HERE/"tree.stdout").read_bytes()==(HERE/"tree.log").read_bytes()
 assert c.prove_lock(HERE,pins)==r["lock"]
 md,keys,meta=c.metadata(HERE,pins);tree=c.effective_tree(HERE)
 expected_tree,expected_meta=c.expected_features(pins)
 assert meta==r["metadata_features"]==expected_meta and tree==r["effective_tree"]==expected_tree
 tool=Path(r["toolchain"]["path"])
 for n in ("rustc","cargo"):c.check(tool/n,r["toolchain"][n])
 return r,pins,keys,expected_tree

def profile(p,root):
 assert set(p)=={"opt_level","debuginfo","debug_assertions","overflow_checks","test"}
 assert p["opt_level"]in (("3",)if root else("0","3"))and p["debuginfo"]==0 and not any(p[k]for k in ("debug_assertions","overflow_checks","test")),p

def artifact_proof(log,keys,expected_tree,root,start_ns,mode):
 target=(HERE/"target").resolve();lib={};all_events=[];final=[];finished=[];build_scripts=[]
 for line in log.read_text().splitlines():
  if not line.strip():continue
  e=json.loads(line);kind=e["reason"]
  assert kind in ("compiler-artifact","compiler-message","build-script-executed","build-finished"),kind
  if kind=="build-finished":finished.append(e["success"]);continue
  key=keys[e["package_id"]];assert key in expected_tree,key
  if kind=="compiler-message":
   assert e["message"]["level"]not in ("error","failure-note"),e["message"]
   continue
  if kind=="build-script-executed":
   build_scripts.append(key);continue
  f=sorted(e["features"]);assert f==expected_tree[key],(key,f,expected_tree[key])
  profile(e["profile"],key==root)
  event={"package":key,"target":e["target"]["name"],"kind":e["target"]["kind"],"features":f,
         "profile":e["profile"],"fresh":e["fresh"]}
  all_events.append(event)
  if key==root:
   assert e["target"]["name"]=="fixture"and e["target"]["kind"]==["bin"]and not e["fresh"]and e.get("executable")
   p=Path(e["executable"]).resolve();assert p.is_relative_to(target)and p.is_file()and p.stat().st_mtime_ns>=start_ns
   with p.open("rb")as file:assert file.read(4)==b"\x7fELF"
   final.append(p)
   continue
  if not any(x in ("lib","rlib","proc-macro")for x in e["target"]["kind"]):continue
  assert e["fresh"]==(mode=="counting"),(mode,key,e["fresh"])
  files=[]
  for n in e["filenames"]:
   p=Path(n).resolve()
   if p.suffix not in (".rlib",".rmeta",".so"):continue
   assert p.is_file()and p.is_relative_to(target)
   files.append({"path":p.relative_to(target).as_posix(),"bytes":p.stat().st_size,"sha256":c.sha(p,64*M)})
  assert files,(key,event)
  rec={**event,"files":sorted(files,key=lambda v:v["path"])};rec.pop("fresh")
  assert key not in lib or lib[key]==rec,key
  lib[key]=rec
 assert finished==[True],finished
 assert len(final)==1 and set(lib)==set(expected_tree)-{root},(len(final),sorted(lib))
 return final[0],lib,all_events,build_scripts

def link(materialization_sha,resolver_sha):
 r,pins,keys,expected_tree=verify_resolver(materialization_sha,resolver_sha)
 c.no_competitors();initial=c.gate(HERE,True);minima={k:initial[k]for k in ("workspace","tmp","mem")}
 assert target_prelude()==r["target_prelude"],"resolver target prelude changed or contains build artifacts"
 for n in ("binaries","build-system.stdout","build-system.stderr","build-counting.stdout","build-counting.stderr","build-receipt.json"):
  assert not (HERE/n).exists(),n
 (HERE/"binaries").mkdir(mode=0o700)
 tool=Path(r["toolchain"]["path"]);env=c.private_env(HERE,tool)
 assert tool_proof(tool,env)==r["toolchain"]
 prefix=["/usr/bin/taskset","-c",str(r["cpu"]),str(tool/"cargo")]
 records=[];start=time.monotonic()
 receipt={"state":"incomplete","base":c.BASE,"product_sha256":c.PRODUCT,"materialization_sha256":materialization_sha,
     "guard_sha256":c.sha(Path(__file__)),"resolver_sha256":resolver_sha,"lock":r["lock"],"cpu":r["cpu"],"toolchain":r["toolchain"],
     "initial":initial,"records":records,"links":{}}
 c.install_signals()
 try:
  dependency=None
  for mode in ("system","counting"):
   cmd=prefix+["rustc","--release","--locked","--offline","--jobs","1","--bin","fixture","--message-format=json-render-diagnostics"]
   if mode=="counting":cmd+=["--","--cfg","count_alloc"]
   stamp=time.time_ns()
   call("build-"+mode,cmd,env,minima,records,900,16*M)
   root=pins["root"]+"@"+pins["root_version"]
   p,artifacts,events,scripts=artifact_proof(HERE/("build-"+mode+".stdout"),keys,expected_tree,root,stamp,mode)
   if dependency is None:dependency=artifacts
   else:assert artifacts==dependency,"dependency artifact identity changed between links"
   binpath=HERE/"binaries"/("fixture-"+mode)
   assert not binpath.exists();shutil.copyfile(p,binpath);binpath.chmod(0o700)
   assert c.sha(binpath,64*M)==c.sha(p,64*M)
   receipt["links"][mode]={"path":binpath.relative_to(HERE).as_posix(),"bytes":binpath.stat().st_size,"sha256":c.sha(binpath,64*M),
       "root_artifact":p.relative_to(HERE/"target").as_posix(),"fresh_events":events,"build_scripts":scripts}
   assert c.prove_lock(HERE,pins)==r["lock"]
  assert receipt["links"]["system"]["sha256"]!=receipt["links"]["counting"]["sha256"]
  receipt["dependency_artifacts"]=dependency
  verify_resolver(materialization_sha,resolver_sha);c.accumulate(minima,c.gate(HERE))
  receipt["state"]="LINK_COMPLETE"
 except BaseException as e:
  receipt["failure"]=repr(e)[:4096];raise
 finally:
  receipt.update(minimum_resources=minima,elapsed_s=time.monotonic()-start,
       logs=logs(("build-system.stdout","build-system.stderr","build-counting.stdout","build-counting.stderr"),16*M))
  c.save(HERE/"build-receipt.json",receipt)
 print("LINK_DONE",c.sha(HERE/"build-receipt.json"),[(k,v["sha256"])for k,v in receipt["links"].items()])

def verify_build(materialization_sha,resolver_sha,build_sha):
 r,pins,keys,expected_tree=verify_resolver(materialization_sha,resolver_sha)
 p=HERE/"build-receipt.json";assert c.sha(p,4*M)==build_sha
 b=json.loads(p.read_text())
 assert b["state"]=="LINK_COMPLETE"and b["base"]==c.BASE and b["product_sha256"]==c.PRODUCT
 assert b["materialization_sha256"]==materialization_sha and b["resolver_sha256"]==resolver_sha and b["guard_sha256"]==c.sha(Path(__file__))
 assert b["lock"]==r["lock"]and b["toolchain"]==r["toolchain"]and b["cpu"]==r["cpu"]
 assert [(v["name"],v["exit"],v["stop"])for v in b["records"]]==[("build-system",0,None),("build-counting",0,None)]
 checked_logset(b)
 assert set(b["links"])=={"system","counting"}and b["links"]["system"]["sha256"]!=b["links"]["counting"]["sha256"]
 root=pins["root"]+"@"+pins["root_version"]
 assert set(b["dependency_artifacts"])==set(expected_tree)-{root}
 target=(HERE/"target").resolve()
 for key,v in b["dependency_artifacts"].items():
  assert v["features"]==expected_tree[key];profile(v["profile"],False)
  for f in v["files"]:
   path=(target/f["path"]).resolve();assert path.is_relative_to(target);c.check(path,f)
 for name,v in b["links"].items():
  elf=HERE/v["path"];assert elf==HERE/"binaries"/("fixture-"+name)and os.access(elf,os.X_OK);c.check(elf,v)
  with elf.open("rb")as f:assert f.read(4)==b"\x7fELF"
 return b

def main():
 os.umask(0o077)
 if len(sys.argv)==5 and sys.argv[1]=="--explicit-resolver-only-grant":
  cpu=int(sys.argv[4]);assert cpu in os.sched_getaffinity(0)
  resolve(sys.argv[2],sys.argv[3],cpu)
 elif len(sys.argv)==4 and sys.argv[1]=="--explicit-link-grant":
  link(sys.argv[2],sys.argv[3])
 else:raise SystemExit("resolver-only: MATERIALIZATION_SHA TOOL_BIN CPU; link: MATERIALIZATION_SHA RESOLVER_SHA")
if __name__=="__main__":main()
