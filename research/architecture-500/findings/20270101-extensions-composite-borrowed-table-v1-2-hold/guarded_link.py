#!/usr/bin/env python3
"""Fresh locked phase only. Never runs on import; only root-granted serial link."""
import hashlib,json,os,shutil,signal,subprocess,sys,time,tomllib
from pathlib import Path
import own_child as ownership
M=1024*1024
PHASE=Path(__file__).resolve().parent
INPUT=PHASE
ROOT=PHASE/"runs"
PRODUCT="cdd216a36ce2bc0bb871178d893751c037c3365c5eeae903756f03eaf1240213"
SOURCE_MANIFEST=PHASE/"source-manifest.json"
SOURCE_MANIFEST_SHA="d517726a91fda8681536afdab255eb1331fedfcf28868f9b5a80c3e7d69de3f4"
SOURCE={}
GENERATED={}
DEP=PHASE/"fresh-dependencies.json"
EXT_LOCK="7a7fb7240f089d6aa5f8567d2ee90829724d4e80bce0a9d73bae76bb76b9c39a"
DESKTOP_LOCK="e34977e464854e86e78b91e4e5fef7c0ac5abcde0c9a5a0de0ff59f9b90a9b96"
LOCK_SHA="9554a729ccb966796f99026885365bae1006bd1f18ee1d26a4fa21fea9416e6b"
MANIFEST_SHA="632e4451afb51c420fb04dfc611c81a26952ffa6cba92306dc87873acd6cc66f"
BASE="3c7dc2ac7e807c42d93db4c94d3239df0113e9bb"
TREE="229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840"
REPO=PHASE.parent/"ext-native-git-revision-v2-20270101/repo"
ROOT_NAME="ext-json-report-borrowed-table-v1-phase"
CLOCK={"rustix","bitflags","linux-raw-sys","libc","errno","windows-sys","windows-link"}
REGISTRY="registry+https://github.com/rust-lang/crates.io-index"
PROFILE_POLICY={"root":{"opt_level":"3","debuginfo":0,"debug_assertions":False,"overflow_checks":False,"test":False},"dependency_opt_levels":["0","3"],"codegen_units":4,"strip":"debuginfo","cargo_config":"none","ambient_cargo_rust_overrides":"removed"}
def profile_check(p,root=False):
 assert set(p)==set(PROFILE_POLICY["root"]),p
 if root:assert p==PROFILE_POLICY["root"],p
 else:
  assert p["opt_level"] in PROFILE_POLICY["dependency_opt_levels"] and all(p[k]==v for k,v in PROFILE_POLICY["root"].items() if k!="opt_level"),p
def no_cargo_config():
 # Cargo searches the invocation directory and ancestors, then its
 # isolated CARGO_HOME. A path dependency's workspace does not own config.
 for parent in (PHASE,*PHASE.parents):
  for name in ("config","config.toml"):
   q=parent/".cargo"/name;assert not q.exists() and not q.is_symlink(),q
 for name in ("config","config.toml"):
  q=ROOT/"cargo-home"/name;assert not q.exists() and not q.is_symlink(),q
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for c in iter(lambda:f.read(M),b""):h.update(c)
 return h.hexdigest()
GUARD_SHA=sha(Path(__file__))
assert not sys.flags.optimize and sha(SOURCE_MANIFEST)==SOURCE_MANIFEST_SHA and not SOURCE_MANIFEST.is_symlink()
MNF=json.loads(SOURCE_MANIFEST.read_text());SOURCE=MNF["source"];GENERATED=MNF["generated"];FEATURES=MNF["artifact_features"];VERSIONS=MNF["lock_versions"];META_FEATURES=MNF["metadata_features"]
assert not DEP.is_symlink()
DEP_SHA=sha(DEP) if DEP.is_file() else ""
def verify(p,r):
 p=Path(p)
 assert p.is_file() and not p.is_symlink() and p.stat().st_size==r["bytes"] and sha(p)==r["sha256"],p
def free(p):
 v=os.statvfs(p);return v.f_bavail*v.f_frsize
def available():
 # MemAvailable is host-visible. Respect finite visible cgroup limits
 # at the current group and each mounted parent; v1/v2 are optional.
 host=next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
 candidates=set()
 for line in Path("/proc/self/cgroup").read_text().splitlines():
  _,controllers,rel=line.split(":",2)
  if not controllers:
   root=Path("/sys/fs/cgroup");names=("memory.max","memory.current")
  elif "memory" in controllers.split(","):
   root=Path("/sys/fs/cgroup/memory");names=("memory.limit_in_bytes","memory.usage_in_bytes")
  else:
   continue
  root=root.resolve();cur=(root/rel.lstrip("/")).resolve()
  assert cur.is_relative_to(root),(root,cur)
  # In a namespaced mount, the visible mount root may itself be the group.
  candidates.add((root,*names))
  while cur!=root:
   candidates.add((cur,*names));cur=cur.parent
 for p,limit_name,current_name in candidates:
  limit=p/limit_name;current=p/current_name
  if not limit.exists() or not current.exists():continue
  cap=limit.read_text().strip()
  if cap=="max":continue
  ceiling=int(cap);used=int(current.read_text().strip())
  assert ceiling>=0 and used>=0,(p,ceiling,used)
  host=min(host,max(0,ceiling-used)//1024)
 return host
def resource(initial=False):
 w,t,m=free(PHASE),free("/tmp"),available()
 assert w>=(8 if initial else 2)*1024*M and t>=(512 if initial else 128)*M and m>=(4 if initial else 1.5)*1024*1024,(w,t,m,initial)
 return w,t,m
def repo_check():
 env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
 env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null",GIT_TERMINAL_PROMPT="0")
 def git(*args):return subprocess.check_output(["git","-C",str(REPO),*args],text=True,env=env).strip()
 assert git("rev-parse","HEAD")==BASE and git("rev-parse","HEAD^{tree}")==TREE and git("status","--porcelain")==""
 assert (PHASE/MNF["sdk"]["checkout"]).resolve()==REPO.resolve()
 assert sha(REPO/"Cargo.lock")==EXT_LOCK and sha(PHASE/"provenance/ext-Cargo.lock")==EXT_LOCK
def validate():
 assert sha(Path(__file__))==GUARD_SHA and sha(SOURCE_MANIFEST)==SOURCE_MANIFEST_SHA
 no_cargo_config()
 repo_check()
 verify(PHASE/"run_phase.py",MNF["runner"])
 for n,r in SOURCE.items():verify(INPUT/n,r)
 for n,r in GENERATED.items():verify(PHASE/n,r)
 proof=subprocess.check_output([sys.executable,"-B","extract.py"],cwd=PHASE,text=True,timeout=60)
 checked={}
 for line in proof.splitlines():
  n,size,h=line.split();assert n not in checked;checked[n]={"bytes":int(size),"sha256":h}
 assert checked==GENERATED,"source extraction drift"
 assert sha(PHASE/"Cargo.toml")==MANIFEST_SHA and sha(PHASE/"Cargo.lock")==LOCK_SHA
 ext={r["name"]:r for r in tomllib.loads((REPO/"Cargo.lock").read_text())["package"]}
 sdk=ext["proteus-extension"].copy();sdk["dependencies"]=[x for x in sdk["dependencies"] if x!="ureq"];ext["proteus-extension"]=sdk
 todo=["proteus-extension","roxmltree"];rows={}
 while todo:
  name=todo.pop()
  if name in rows:continue
  rows[name]=ext[name].copy();todo.extend(d.split()[0] for d in rows[name].get("dependencies",[]))
 assert len(rows)==18 and {n for n,r in rows.items() if "source" not in r}=={"proteus-extension","proteus-extension-line-frame"}
 desktop=PHASE/"provenance/desktop-Cargo.lock";assert sha(desktop)==DESKTOP_LOCK
 clock={r["name"]:r.copy() for r in tomllib.loads(desktop.read_text())["package"] if r["name"] in CLOCK and r["version"]==VERSIONS[r["name"]]}
 assert set(clock)==CLOCK and not (set(rows)&CLOCK) and clock["bitflags"].pop("dependencies")==["serde_core"]
 rows.update(clock)
 rows[ROOT_NAME]={"name":ROOT_NAME,"version":"0.0.0","dependencies":["anyhow","proteus-extension","roxmltree","rustix","serde","serde_json"]}
 assert len(rows)==26 and {n:r["version"] for n,r in rows.items()}==VERSIONS
 for r in rows.values():
  if "source" in r:assert r["source"]==REGISTRY and len(r["checksum"])==64
 out="# This file is automatically @generated by Cargo.\n# It is not intended for manual editing.\nversion = 4\n"
 for k,p in sorted(rows.items()):
  out+="\n[[package]]\n"
  for a in ("name","version","source","checksum"):
   if a in p:out+=a+" = "+json.dumps(p[a])+"\n"
  if "dependencies" in p:
   dep=[]
   for d in p["dependencies"]:
    a,*v=d.split(" ");assert a in rows and (not v or v==[rows[a]["version"]]);dep.append(a)
   out+="dependencies = [\n"+"".join(" "+json.dumps(d)+",\n" for d in dep)+"]\n"
 assert out.encode()==(PHASE/"Cargo.lock").read_bytes()
 return rows
def archives(rows):
 found={}
 for p in (ROOT/"cargo-home/registry/cache").glob("*/*.crate"):
  name=next(n for n,r in rows.items() if p.name==n+"-"+r["version"]+".crate")
  assert rows[name]["source"]==REGISTRY and name not in found and sha(p)==rows[name]["checksum"],name
  found[name]={"bytes":p.stat().st_size,"sha256":sha(p)}
 assert {n for n in META_FEATURES if rows[n].get("source")}<=set(found)
 return found
def guarded(cmd,env,out,err,seconds):
 ownership.pending();resource(True);start=time.monotonic();minima=list(resource());cleanup={}
 with out.open("xb") as f,err.open("xb") as e:
  with ownership.owned(cmd,cleanup=cleanup,cwd=PHASE,env=env,stdout=f,stderr=e) as (p,cleanup):
   while True:
    ownership.pending();q=resource();minima=[min(a,b) for a,b in zip(minima,q)]
    assert out.stat().st_size+err.stat().st_size<=16*M,"log limit"
    assert time.monotonic()-start<seconds,"deadline"
    if ownership.leader_exited(p):break
    time.sleep(.2)
  q=resource();minima=[min(a,b) for a,b in zip(minima,q)]
  assert out.stat().st_size+err.stat().st_size<=16*M,"log limit"
  assert time.monotonic()-start<seconds,"deadline"
  assert p.returncode==0,(p.returncode,err)
 return {"seconds":time.monotonic()-start,"minimum":minima,"stdout_sha256":sha(out),"stderr_sha256":sha(err),"cleanup":cleanup}
def verify_dependencies(rows):
 assert DEP.is_file() and not DEP.is_symlink()
 d=json.loads(DEP.read_text())
 assert d["source_lock_sha256"]=={"extension":EXT_LOCK,"clock":DESKTOP_LOCK,"phase":LOCK_SHA}
 assert d["manifest_sha256"]==MANIFEST_SHA and d["clock_features"]=="minimal time only; actual pinned SDK path crate, json-render no http-api"
 assert d["sdk_origin"]=={"base":BASE,"tree":TREE} and d["archives"]==archives(rows)
 assert d["profile_policy"]==PROFILE_POLICY;no_cargo_config()
 tool=Path(os.environ.get("PROTEUS_RUST_BIN",str(PHASE.parent/"toolchain-1.100.1/install/bin"))).resolve()
 verify(tool/"rustc",d["rustc"]);verify(tool/"cargo",d["cargo"])
 seen=set();target=(ROOT/"target").resolve()
 for a in d["artifacts"]:
  name=a["name"];assert name in rows
  assert a["version"]==rows[name]["version"] and a["source"]==rows[name].get("source") and a["checksum"]==rows[name].get("checksum")
  assert a["features"]==FEATURES[name]
  assert a["kind"]==(["proc-macro"] if name=="serde_derive" else ["lib"]),a["kind"]
  profile_check(a["profile"])
  assert a["files"]
  for f in a["files"]:
   q=(target/f["path"]).resolve();assert q.is_relative_to(target)
   verify(q,f)
  seen.add(name)
 assert seen==set(FEATURES) and len(d["artifacts"])==len(FEATURES)
 return d
def identity(p):
 p=Path(p);assert p.is_file() and not p.is_symlink(),p
 return {"bytes":p.stat().st_size,"sha256":sha(p)}
def freeze_links(modes,rows=None):
 # Bind raw receipt bytes, command/log/ELF identities and exact realized
 # dependency artifacts, not just parsed receipt dictionaries.
 if rows is None:rows=validate()
 dep=verify_dependencies(rows)
 if DEP_SHA:assert sha(DEP)==DEP_SHA,"dependency manifest changed since guard entry"
 files={};receipts={}
 def freeze(path):
  path=Path(path);p=path.resolve()
  assert p.is_relative_to(PHASE) and not path.is_symlink()
  rel=str(p.relative_to(PHASE))
  current=identity(p)
  assert rel not in files or files[rel]==current,rel
  files[rel]=current;return current
 for path in (DEP,SOURCE_MANIFEST,Path(__file__),PHASE/"run_phase.py",PHASE/"own_child.py",PHASE/"phase_supervision.py",PHASE/"Cargo.lock",PHASE/"Cargo.toml"):
  freeze(path)
 for a in dep["artifacts"]:
  for f in a["files"]:
   q=ROOT/"target"/f["path"]
   assert freeze(q)=={"bytes":f["bytes"],"sha256":f["sha256"]}
 for mode in modes:
  stage=ROOT/f"ext-json-report-borrowed-table-v1-{mode}"
  assert stage.is_dir() and not stage.is_symlink()
  rp=stage/"receipt.json";raw=freeze(rp);r=json.loads(rp.read_bytes())
  assert r["mode"]==mode and r["product_sha256"]==PRODUCT and r["source_manifest_sha256"]==SOURCE_MANIFEST_SHA
  assert r["source"]==SOURCE and r["generated"]==GENERATED and r["profile_policy"]==PROFILE_POLICY
  assert r["dependency_manifest_sha256"]==files[str(DEP.relative_to(PHASE))]["sha256"] and r["guard_sha256"]==files[str(Path(__file__).resolve().relative_to(PHASE))]["sha256"]
  elf=stage/("fixture-"+mode);assert Path(r["elf"]).resolve()==elf.resolve()
  assert freeze(elf)=={"bytes":r["elf_bytes"],"sha256":r["elf_sha256"]} and os.access(elf,os.X_OK)
  with elf.open("rb") as f:assert f.read(4)==b"\x7fELF"
  names=["command.json","metadata.json","metadata.stderr","tree.stdout","tree.stderr","build.jsonl","build.stderr",elf.name]
  actual={n:freeze(stage/n) for n in names}
  assert r["linked_files"]==actual
  for receipt,stdout,stderr in [("metadata","metadata.json","metadata.stderr"),("tree","tree.stdout","tree.stderr"),("build","build.jsonl","build.stderr")]:
   assert actual[stdout]["sha256"]==r[receipt]["stdout_sha256"] and actual[stderr]["sha256"]==r[receipt]["stderr_sha256"]
   c=r[receipt]["cleanup"]
   assert not c["live_before"] and not c["live_after"] and not c["inspection_errors"] and not c["kill_errors"] and c["leader_rc"]==0
  assert freeze(rp)==raw,"receipt changed during freeze"
  receipts[mode]=r
 if set(receipts)=={"system","counting"}:
  assert receipts["system"]["elf_sha256"]!=receipts["counting"]["elf_sha256"]
 return {"receipts":receipts,"files":files}
def verify_all():
 return freeze_links(("system","counting"))["receipts"]
def main():
 if len(sys.argv)!=4 or sys.argv[1]!="--explicit-link-grant" or sys.argv[2] not in ("system","counting"):
  raise SystemExit("requires --explicit-link-grant system|counting CPU")
 mode=sys.argv[2];cpu=int(sys.argv[3]);assert cpu in os.sched_getaffinity(0)
 resource(True);rows=validate()
 tool=Path(os.environ.get("PROTEUS_RUST_BIN",str(PHASE.parent/"toolchain-1.100.1/install/bin"))).resolve()
 rustc=tool/"rustc";cargo=tool/"cargo";assert rustc.is_file() and cargo.is_file()
 assert sha(rustc)=="4b5fa0c9e8728ad557ac46724cfeee63b8e5849dd3c3e93f9f21ff32967730df" and sha(cargo)=="f5feea24962b670205ff7e8d9d465e4a2444f8e5b741beb063d3060d09c40f7f"
 rv=subprocess.check_output([rustc,"-vV"],text=True);cv=subprocess.check_output([cargo,"-V"],text=True)
 assert "release: 1.100.1\n" in rv and "commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf\n" in rv and "host: x86_64-unknown-linux-gnu\n" in rv and cv.startswith("cargo 1.100.1 ")
 cc=shutil.which("cc");ld=shutil.which("ld");assert cc and ld
 stage=ROOT/f"ext-json-report-borrowed-table-v1-{mode}"
 assert not stage.exists()
 prior_system=None
 if mode=="system":
  assert not ROOT.exists() and not DEP.exists() and not DEP_SHA
  ROOT.mkdir(mode=0o700)
  for n in ("cargo-home","tmp","home"):(ROOT/n).mkdir(mode=0o700)
 else:
  prev=ROOT/"ext-json-report-borrowed-table-v1-system";assert DEP.is_file() and prev.is_dir()
  pr=json.loads((prev/"receipt.json").read_text());assert pr["mode"]=="system" and pr["product_sha256"]==PRODUCT and pr["dependency_manifest_sha256"]==sha(DEP)
  assert pr["source_manifest_sha256"]==SOURCE_MANIFEST_SHA and pr["guard_sha256"]==sha(Path(__file__)) and pr["profile_policy"]==PROFILE_POLICY
  assert sha(prev/"fixture-system")==pr["elf_sha256"]
  assert DEP_SHA==sha(DEP)
  prior_system=freeze_links(("system",),rows)
 stage.mkdir(mode=0o700)
 # Exact Cargo manifest owns the release profile. Do not inherit any
 # CARGO_PROFILE_* / CARGO_BUILD_* / CARGO_TARGET_* / RUST* override,
 # registry credential, wrapper, or askpass from the parent process.
 allow={"PATH","LANG","LC_ALL","LC_CTYPE","TZ","SSL_CERT_FILE","SSL_CERT_DIR","CURL_CA_BUNDLE","REQUESTS_CA_BUNDLE","HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","NO_PROXY","http_proxy","https_proxy","all_proxy","no_proxy"}
 env={k:v for k,v in os.environ.items() if k in allow}
 no_cargo_config()
 env.update(PATH=str(tool)+":"+env.get("PATH",""),RUSTC=str(rustc),CARGO_HOME=str(ROOT/"cargo-home"),CARGO_TARGET_DIR=str(ROOT/"target"),CARGO_BUILD_JOBS="1",CARGO_INCREMENTAL="0",CARGO_NET_RETRY="0",CARGO_HTTP_TIMEOUT="60",GIT_TERMINAL_PROMPT="0",GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null",HOME=str(ROOT/"home"),TMPDIR=str(ROOT/"tmp"),PYTHONDONTWRITEBYTECODE="1")
 for k in ("TMP","TEMP","TEMPDIR"):env[k]=env["TMPDIR"]
 prefix=["taskset","-c",str(cpu),str(cargo)]
 meta_out,meta_err=stage/"metadata.json",stage/"metadata.stderr"
 meta=guarded(prefix+["metadata","--locked","--format-version=1","--filter-platform","x86_64-unknown-linux-gnu"],env,meta_out,meta_err,300)
 assert sha(PHASE/"Cargo.lock")==LOCK_SHA
 md=json.loads(meta_out.read_text());packages={r["id"]:r for r in md["packages"]}
 for p in packages.values():
  n=p["name"];assert n in rows and p["version"]==rows[n]["version"] and p["source"]==rows[n].get("source")
  if n in (ROOT_NAME,"proteus-extension","proteus-extension-line-frame"):
   manifests={ROOT_NAME:PHASE/"Cargo.toml","proteus-extension":REPO/"sdk/Cargo.toml","proteus-extension-line-frame":REPO/"support/line-frame/Cargo.toml"}
   assert Path(p["manifest_path"]).resolve()==manifests[n].resolve()
 root=md["resolve"]["root"];assert packages[root]["name"]==ROOT_NAME
 rootnode=next(n for n in md["resolve"]["nodes"] if n["id"]==root)
 assert {packages[d["pkg"]]["name"] for d in rootnode["deps"]}=={"anyhow","proteus-extension","roxmltree","rustix","serde","serde_json"}
 # The Linux resolver may list target-only backend packages beyond
 # the actually compiled root graph. Their exact feature metadata is
 # checked separately from the effective tree and realized artifacts.
 resolved={}
 for node in md["resolve"]["nodes"]:
  name=packages[node["id"]]["name"];assert name not in resolved
  resolved[name]=sorted(node["features"])
 assert resolved==META_FEATURES,(resolved,META_FEATURES)
 tree_out,tree_err=stage/"tree.stdout",stage/"tree.stderr"
 tree=guarded(prefix+["tree","--locked","--target","x86_64-unknown-linux-gnu","--edges","normal,build","--prefix","none","--format","{p}"],env,tree_out,tree_err,120)
 effective=set()
 for line in tree_out.read_text().splitlines():
  n,v,*_=line.split();assert n in rows and v=="v"+rows[n]["version"],line
  effective.add(n)
 assert effective==set(FEATURES)|{ROOT_NAME},effective
 verified_archives=archives(rows)
 cmd=prefix+["rustc","--release","--locked","--bin","fixture","--message-format=json-render-diagnostics","--","-C","linker="+cc]
 if mode=="counting":cmd+=["--cfg","count_alloc"]
 (stage/"command.json").write_text(json.dumps(cmd,indent=2)+"\n")
 build_out,build_err=stage/"build.jsonl",stage/"build.stderr"
 build=guarded(cmd,env,build_out,build_err,1200)
 ev=[json.loads(s) for s in build_out.read_text().splitlines() if s.startswith("{")]
 assert any(e.get("reason")=="build-finished" and e.get("success") is True for e in ev)
 art=[];seen=set();el=[]
 target=(ROOT/"target").resolve()
 for e in ev:
  if e.get("reason")!="compiler-artifact":continue
  p=packages[e["package_id"]];name=p["name"];kind=e["target"]["kind"]
  profile_check(e["profile"],root=name==ROOT_NAME)
  if name==ROOT_NAME:
   if e["target"]["name"]=="fixture" and e.get("executable"):
    assert e["fresh"] is False;el.append(Path(e["executable"]).resolve())
   continue
  if not any(k in ("lib","rlib","proc-macro") for k in kind):continue
  feats=sorted(e["features"])
  assert kind==(["proc-macro"] if name=="serde_derive" else ["lib"]),(name,kind)
  assert name in FEATURES and feats==FEATURES[name],(name,feats)
  files=[]
  for f in e["filenames"]:
   q=Path(f).resolve()
   if q.suffix not in (".rlib",".rmeta",".so"):continue
   assert q.is_file() and q.is_relative_to(target)
   files.append({"path":str(q.relative_to(target)),"bytes":q.stat().st_size,"sha256":sha(q)})
  assert files,(name,kind)
  rec={"name":name,"version":p["version"],"source":p["source"],"checksum":rows[name].get("checksum"),"kind":kind,"features":feats,"profile":e["profile"],"files":sorted(files,key=lambda x:x["path"])}
  if rec not in art:art.append(rec)
  seen.add(name)
 assert seen==set(FEATURES) and len(art)==len(FEATURES),seen
 assert len(el)==1 and el[0].is_relative_to(target) and el[0].is_file()
 with el[0].open("rb") as f:assert f.read(4)==b"\x7fELF"
 dependency={"source_lock_sha256":{"extension":EXT_LOCK,"clock":DESKTOP_LOCK,"phase":LOCK_SHA},"manifest_sha256":MANIFEST_SHA,"rustc":{"version":rv,"bytes":rustc.stat().st_size,"sha256":sha(rustc)},"cargo":{"version":cv,"bytes":cargo.stat().st_size,"sha256":sha(cargo)},"linker":{"cc":subprocess.check_output([cc,"--version"],text=True).splitlines()[0],"ld":subprocess.check_output([ld,"--version"],text=True).splitlines()[0]},"artifacts":sorted(art,key=lambda r:(r["name"],r["kind"],r["features"])),"clock_features":"minimal time only; actual pinned SDK path crate, json-render no http-api","sdk_origin":{"base":BASE,"tree":TREE},"archives":verified_archives,"profile_policy":PROFILE_POLICY}
 raw=json.dumps(dependency,sort_keys=True,indent=2)+"\n"
 if mode=="system":
  with DEP.open("x") as f:f.write(raw)
 else:assert DEP.read_text()==raw,"fresh dependency provenance changed"
 assert sha(PHASE/"Cargo.lock")==LOCK_SHA;validate();verify_dependencies(rows)
 if mode=="counting":assert prior_system==freeze_links(("system",),rows),"System evidence changed across Counting link"
 elf=stage/("fixture-"+mode);shutil.copyfile(el[0],elf);elf.chmod(0o700)
 if mode=="counting":assert sha(elf)!=pr["elf_sha256"]
 names=["command.json","metadata.json","metadata.stderr","tree.stdout","tree.stderr","build.jsonl","build.stderr",elf.name]
 receipt={"mode":mode,"cpu":cpu,"elf":str(elf),"elf_sha256":sha(elf),"elf_bytes":elf.stat().st_size,"product_sha256":PRODUCT,"source_manifest_sha256":SOURCE_MANIFEST_SHA,"source":SOURCE,"generated":GENERATED,"profile_policy":PROFILE_POLICY,"dependency_manifest_sha256":sha(DEP),"guard_sha256":GUARD_SHA,"metadata":meta,"tree":tree,"build":build,"linked_files":{n:identity(stage/n) for n in names}}
 with (stage/"receipt.json").open("x") as f:f.write(json.dumps(receipt,indent=2)+"\n")
 snapshot=freeze_links(("system",) if mode=="system" else ("system","counting"),rows)
 assert snapshot["receipts"][mode]==receipt
 if prior_system is not None:
  assert all(snapshot["files"][n]==v for n,v in prior_system["files"].items())
 print(json.dumps(receipt))
if __name__=="__main__":
 ownership.install();main()
