#!/usr/bin/env python3
"""Shared read-only provenance and fail-closed isolated process supervision."""
import hashlib,io,json,os,re,shutil,signal,subprocess,sys,tarfile,time,tomllib,tempfile
from pathlib import Path,PurePosixPath

M=1024*1024
BASE="0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6"
PRODUCT="cc260ac39b006bae6f2f958956011937f9dce492122ad299d94b25ae5f7b12ff"
LOCK="e34977e464854e86e78b91e4e5fef7c0ac5abcde0c9a5a0de0ff59f9b90a9b96"
REGISTRY="registry+https://github.com/rust-lang/crates.io-index"
HELPER="537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"
HERE=Path(__file__).resolve().parent

def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha(p,cap=None):
 p=Path(p);assert p.is_file()and not p.is_symlink()
 n=p.stat().st_size
 if cap is not None:assert n<=cap,(p,n,cap)
 with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def ident(data):return {"bytes":len(data),"sha256":sha_bytes(data),"git_blob":blob(data)}
def check(p,record):
 p=Path(p);assert p.is_file()and not p.is_symlink()and p.stat().st_size==record["bytes"],p
 assert sha(p,record["bytes"])==record["sha256"],p
def put(p,b):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb")as f:f.write(b)
def save(p,obj):put(p,(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode())
def resources(where):
 host=next(int(l.split()[1])*1024 for l in Path("/proc/meminfo").read_text().splitlines()if l.startswith("MemAvailable:"))
 candidates=set();observed=0;finite=[]
 for line in Path("/proc/self/cgroup").read_text().splitlines():
  _,controllers,rel=line.split(":",2)
  if not controllers:
   root=Path("/sys/fs/cgroup");names=("memory.max","memory.current")
  elif "memory" in controllers.split(","):
   root=Path("/sys/fs/cgroup/memory");names=("memory.limit_in_bytes","memory.usage_in_bytes")
  else:continue
  root=root.resolve();cur=(root/rel.lstrip("/")).resolve();assert cur.is_relative_to(root)
  candidates.add((root,*names))
  while cur!=root:candidates.add((cur,*names));cur=cur.parent
 for path,limit_name,current_name in candidates:
  lim,used=path/limit_name,path/current_name
  if not lim.is_file()or not used.is_file():continue
  value=lim.read_text().strip();usage=int(used.read_text().strip());assert usage>=0
  observed+=1
  if value!="max":
   ceiling=int(value);assert ceiling>=0
   finite.append(max(0,ceiling-usage))
 effective=min([host,*finite])
 return {"workspace":shutil.disk_usage(where).free,"tmp":shutil.disk_usage("/tmp").free,"mem":effective,
    "host_mem":host,"cgroup":{"status":"finite"if finite else"observed-unlimited"if observed and observed==len(candidates)else"unobservable",
       "headroom":min(finite)if finite else None,"observed_levels":observed}}
def gate(where,initial=False):
 q=resources(where)
 assert q["workspace"]>=(8 if initial else 2)*1024*M and q["tmp"]>=(512 if initial else 128)*M and q["mem"]>=(4 if initial else 1.5)*1024*M,q
 return q
def accumulate(minima,q):
 for k in ("workspace","tmp","mem"):
  minima[k]=min(minima.get(k,q[k]),q[k])
def private_env(stage,tool=None):
 stage=Path(stage).resolve()
 path="/usr/bin:/bin"
 if tool is not None:path=str(Path(tool).resolve())+":"+path
 e={"PATH":path,"HOME":str(stage/"home"),"TMPDIR":str(stage/"tmp"),"LANG":"C","LC_ALL":"C","TZ":"UTC",
    "XDG_CACHE_HOME":str(stage/"home/cache"),"XDG_CONFIG_HOME":str(stage/"home/config"),
    "XDG_STATE_HOME":str(stage/"home/state"),"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
    "GIT_TERMINAL_PROMPT":"0","RUST_BACKTRACE":"0"}
 if tool is not None:
  e.update(RUSTC=str(Path(tool).resolve()/"rustc"),CARGO_HOME=str(stage/"cargo-home"),
    CARGO_TARGET_DIR=str(stage/"target"),CARGO_BUILD_JOBS="1",CARGO_INCREMENTAL="0",
    CARGO_NET_OFFLINE="true",CARGO_TERM_COLOR="never",CARGO_NET_RETRY="0")
 return e
def no_competitors():
 names=set(subprocess.check_output(["/usr/bin/ps","-eo","comm="],text=True,env={"PATH":"/usr/bin:/bin","LC_ALL":"C"}).split())
 assert not names&{"cargo","rustc","ld","ld.lld","rust-lld","cc1","cc1plus","clang","gcc","zig","fixture","fixture-system","fixture-counting"}

def archive_members(archive,row):
 p=Path(archive);assert p.is_file()and not p.is_symlink()and p.stat().st_size==row["bytes"]<=32*M
 raw=p.read_bytes();assert sha_bytes(raw)==row["sha256"]
 stem=row["name"]+"-"+row["version"]
 files={};dirs=set();total=0
 with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
  for entry in t:
   name=PurePosixPath(entry.name);parts=name.parts
   assert parts and not name.is_absolute()and parts[0]==stem and not any(x in (".","..","")for x in parts)
   rel="/".join(parts[1:])
   if entry.isdir():
    assert rel not in files and rel not in dirs
    dirs.add(rel);continue
   assert entry.isfile()and len(parts)>1 and entry.size>=0 and rel not in files and rel not in dirs and rel!=".cargo-checksum.json"
   total+=entry.size;assert total<=128*M
   f=t.extractfile(entry);data=f.read(entry.size+1)if f else b"";assert len(data)==entry.size
   files[rel]=data
 for name in files:
  p=PurePosixPath(name)
  assert not any(str(a)in files for a in p.parents if str(a)!="."),name
 package=tomllib.loads(files["Cargo.toml"].decode())["package"]
 assert (package["name"],package["version"])==(row["name"],row["version"])
 sums={"files":{n:sha_bytes(b)for n,b in sorted(files.items())},"package":row["sha256"]}
 record={"archive_sha256":row["sha256"],"archive_bytes":len(raw),"cargo_toml_sha256":sha_bytes(files["Cargo.toml"]),
         "files":len(files),"extracted_bytes":total}
 return stem,files,sums,record

def expected_features(pins):
 root=pins["root"]+"@"+pins["root_version"]
 by={q["name"]:q["name"]+"@"+q["version"]for q in pins["archives"]}
 assert len(by)==27
 actual={by[k]:sorted(v)for k,v in pins["expected_artifact_features"].items()}
 meta={by[k]:sorted(v)for k,v in pins["expected_metadata_only"].items()}
 assert len(actual)==21 and len(meta)==2 and not set(actual)&set(meta)
 tree={root:[],**actual}
 return tree,{**tree,**meta}

def prove_lock(stage,pins):
 lock=tomllib.loads((stage/"Cargo.lock").read_text())["package"]
 rows={q["name"]+"@"+q["version"]:q for q in lock};assert len(rows)==len(lock)
 root=pins["root"]+"@"+pins["root_version"]
 archive={q["name"]+"@"+q["version"]:q for q in pins["archives"]}
 assert root in rows and rows[root].get("source")is None and rows[root].get("checksum")is None
 assert set(rows[root]["dependencies"])=={"anyhow","serde","serde_json","serde_yaml","rustix"}
 expected_tree,expected_meta=expected_features(pins)
 assert set(expected_meta)<=set(rows)<=set(archive)|{root},sorted(rows)
 for key,row in rows.items():
  if key==root:continue
  a=archive[key];assert row["source"]==REGISTRY and row["checksum"]==a["sha256"],key
 return {"bytes":(stage/"Cargo.lock").stat().st_size,"sha256":sha(stage/"Cargo.lock"),"packages":sorted(rows)}

def metadata(stage,pins):
 md=json.loads((stage/"metadata.json").read_text())
 root=pins["root"]+"@"+pins["root_version"];keys={}
 authority={q["name"]+"@"+q["version"]:q for q in pins["archives"]}
 for p in md["packages"]:
  key=p["name"]+"@"+p["version"];assert p["id"]not in keys and key not in keys.values();keys[p["id"]]=key
  if key==root:
   assert p["source"]is None and Path(p["manifest_path"]).resolve()==stage/"Cargo.toml"
  else:
   assert key in authority and p["source"]==REGISTRY
   q=authority[key];assert Path(p["manifest_path"]).resolve()==stage/"vendor"/(q["name"]+"-"+q["version"])/"Cargo.toml"
 assert keys[md["resolve"]["root"]]==root
 resolved={keys[n["id"]]:sorted(n["features"])for n in md["resolve"]["nodes"]}
 assert len(resolved)==len(md["resolve"]["nodes"])and set(resolved)==set(keys.values())
 rootnode=next(n for n in md["resolve"]["nodes"]if keys[n["id"]]==root)
 assert {keys[d["pkg"]].split("@")[0]for d in rootnode["deps"]}=={"anyhow","serde","serde_json","serde_yaml","rustix"}
 return md,keys,resolved

def effective_tree(stage):
 found={}
 for line in (stage/"tree.log").read_text().splitlines():
  assert "|"in line,line
  label,features=line.rsplit("|",1)
  m=re.fullmatch(r"([A-Za-z0-9_-]+) v([^ \t]+)(?: .*)?",label.strip());assert m,line
  key=m[1]+"@"+m[2];value=sorted(x for x in features.split(",")if x)
  assert key not in found or found[key]==value,(key,value,found.get(key));found[key]=value
 return found

def verify_vendor(stage,pins,receipt):
 v=json.loads((stage/"vendor-manifest.json").read_text());assert v["base"]==BASE and v["pins_sha256"]==sha(stage/"archive-pins.json")
 check(stage/"vendor-manifest.json",receipt["vendor_manifest"])
 check(stage/".cargo/config.toml",receipt["cargo_config"])
 assert set(p.name for p in (stage/"archives").iterdir())=={q["name"]+"-"+q["version"]+".crate"for q in pins["archives"]}
 assert set(p.name for p in (stage/"vendor").iterdir())==set(v["crates"])
 total=0
 for q in pins["archives"]:
  gate(stage)
  archive=stage/"archives"/(q["name"]+"-"+q["version"]+".crate")
  stem,files,sums,r=archive_members(archive,q);total+=r["extracted_bytes"];assert total<=256*M
  root=stage/"vendor"/stem;c=root/".cargo-checksum.json";stored=v["crates"][stem]
  assert root.is_dir()and not root.is_symlink()and not any(p.is_symlink()for p in root.rglob("*"))
  assert all(stored.get(k)==x for k,x in r.items())
  assert c.is_file()and sha(c)==stored["checksum_file_sha256"]and json.loads(c.read_text())==sums
  actual={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()and p!=c};assert actual==set(files)
  for n,b in files.items():assert (root/n).read_bytes()==b
 assert total==v["extracted_bytes"]

def verify_stage(stage,receipt_sha,with_vendor=True):
 stage=Path(stage).resolve();path=stage/"materialization.json"
 assert sha(path,2*M)==receipt_sha
 r=json.loads(path.read_text());assert r["state"]=="SOURCE_VENDOR_ONLY"and r["base"]==BASE and r["product_sha256"]==PRODUCT
 for n,v in r["files"].items():check(stage/n,v)
 assert sha(stage/"candidate.patch")==PRODUCT and sha(stage/"provenance/Desktop.Cargo.lock")==LOCK
 pins=json.loads((stage/"archive-pins.json").read_text());assert pins["base"]==BASE and pins["desktop_lock_sha256"]==LOCK
 authority={(q["name"],q["version"]):q["checksum"]for q in tomllib.loads((stage/"provenance/Desktop.Cargo.lock").read_text())["package"]if "checksum"in q}
 assert len(pins["archives"])==27 and len({(q["name"],q["version"])for q in pins["archives"]})==27
 for q in pins["archives"]:assert q["sha256"]==authority[(q["name"],q["version"])]
 # Only the exact isolated vendor config is accepted, no parent/global Cargo config.
 for parent in stage.parents:
  for name in ("config","config.toml"):assert not (parent/".cargo"/name).exists()and not (parent/".cargo"/name).is_symlink(),parent
 assert not (stage/".cargo/config").exists()and not (stage/".cargo/config").is_symlink()
 if (stage/"cargo-home").exists():
  for name in ("config","config.toml"):assert not (stage/"cargo-home"/name).exists()and not (stage/"cargo-home"/name).is_symlink()
 if with_vendor:verify_vendor(stage,pins,r)
 return r,pins

def supervision():
 path=HERE/"phase_supervision.py";assert sha(path,65536)==HELPER
 assert not (HERE/"__pycache__").exists();sys.dont_write_bytecode=True
 import phase_supervision as sup
 assert Path(sup.__file__).resolve()==path
 return sup

_interrupt=None
_critical=False
def interrupted(sig,_):
 global _interrupt
 _interrupt=sig
 if not _critical:raise InterruptedError(f"outer signal {sig}")
def install_signals():
 signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)

def controlled(argv,cwd,env,out,err,seconds,log_cap,file_cap,minima,overall_deadline=None):
 # Both named log spools and any compiler output have hard inherited caps.
 # Unreaped leader reserves PGID through cleanup; no poll()/wait() before.
 global _critical
 assert _interrupt is None
 stage=Path(cwd).resolve();sup=supervision()
 begin=time.monotonic();child=None;cleanup=None;stop=None;failure=None;cleanup_failure=None
 before=gate(stage);accumulate(minima,before)
 limit=sup.limit_child_files(file_cap)
 try:
  _critical=True
  child=subprocess.Popen(argv,cwd=stage,env=env,stdout=out,stderr=err,start_new_session=True,preexec_fn=limit)
  _critical=False
  if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
  while not sup.leader_exited(child):
   q=gate(stage);accumulate(minima,q)
   if os.fstat(out.fileno()).st_size+os.fstat(err.fileno()).st_size>log_cap:stop="log-budget";break
   if time.monotonic()-begin>seconds:stop="timeout";break
   if overall_deadline is not None and time.monotonic()>overall_deadline:stop="suite-timeout";break
   time.sleep(.2)
 except BaseException as e:
  failure=repr(e)[:4096]
 finally:
  _critical=True
  try:
   if child is not None:cleanup=sup.cleanup_group(child)
  except BaseException as e:
   cleanup_failure=repr(e)[:4096]
  finally:_critical=False
 if _interrupt is not None:stop="outer-signal"
 elif failure is not None:stop="supervision-exception"
 try:
  after=gate(stage);accumulate(minima,after)
 except BaseException as e:
  after=resources(stage);accumulate(minima,after)
  if stop is None:stop="post-resource-reserve"
  if failure is None:failure=repr(e)[:4096]
 if os.fstat(out.fileno()).st_size+os.fstat(err.fileno()).st_size>log_cap:stop="log-budget"
 if time.monotonic()-begin>seconds:stop="timeout"
 if overall_deadline is not None and time.monotonic()>overall_deadline:stop="suite-timeout"
 if cleanup_failure is not None or cleanup is None:stop="group-cleanup-failed"
 elif cleanup["inspection_errors"]or cleanup["kill_errors"]:stop="group-inspection-or-kill"
 elif cleanup["live_after"]:stop="live-group-after-kill"
 elif stop is None and cleanup["live_before"]:stop="unexpected-live-descendants"
 return {"argv":list(map(str,argv)),"exit":None if child is None else child.returncode,"stop":stop,"wall_s":time.monotonic()-begin,
    "resources_before":before,"resources_after":after,"log_cap":log_cap,"file_cap":file_cap,"cleanup":cleanup,
    "failure":failure,"cleanup_failure":cleanup_failure}
