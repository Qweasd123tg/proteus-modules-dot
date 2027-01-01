#!/usr/bin/env python3
"""Source-authenticated immutable-layer scratch phase: vendor-only or link-only.
Never executes the test fixture; measurement requires the separate run.py grant.
"""
import hashlib, importlib.util, io, json, os, re, selectors, shutil, signal, subprocess, sys, tarfile, time, tomllib
from pathlib import Path, PurePosixPath
# Additive external guard. The already authenticated V1.2 source/vendor
# directory remains byte-identical; only its eventual build outputs are new.
GUARD=Path(__file__).resolve().parent
assert GUARD.name=="desktop-gpui-immutable-layer-scratch-v1-3-guard" and not GUARD.is_symlink()
assert set(x.name for x in GUARD.iterdir())=={"phase.py","run.py"}
assert all(x.is_file() and not x.is_symlink() for x in GUARD.iterdir())
HERE=(GUARD.parent/"desktop-gpui-immutable-layer-scratch-v1-2-phase-20270101").resolve()
assert HERE.parent==GUARD.parent and HERE.name=="desktop-gpui-immutable-layer-scratch-v1-2-phase-20270101"
os.chdir(HERE)
assert sys.dont_write_bytecode and sys.flags.isolated,"invoke python3 -I -B"
ACTUAL_SOURCE_RECEIPT="1d0140118d7dfd1b992f45a71470e69a059fe5d4d0422899b09205b655c667ae"
ACTUAL_VENDOR_RECEIPT="a327ea7d92fea8b99b349987eb30a002c996a23ce5397587316be34e3dbed3ff"
GUARD_REVISION="v1.3-continuous-owned-critical"
BASE="0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6"
ROOT="immutable-layer-scratch-phase@0.1.0"
PRODUCT="665ca90e2c77c0ca328eef990a2351b84e63a97186e4c2a8dd2c4f8965d0ae84"
FIXTURE="e19bc73bdf2b1d6f8386b9a447ee81f618559275a8b3bea356cf2c2385307e19"
PINS="df32a96a923686a86faa7014e07443d5bf5adf81618bc58610c3c3481b11faea"
CARGO="cf9c2104e68bbc378e4effe0cdbfe9bf30886750066fc328a7f086ddbf3f9e8b"
SUPERVISION="537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"
BASE_BLOBS={"sources/base/AGENTS.md":"2ba36ac814f65b3e47ccbbf346c3a64173addcc7","sources/base/Cargo.toml":"b3297c9f93a53d12c1de7968e22f5e79e0ed3b75","sources/base/Cargo.lock":"f9bb0e8eaa71a9b40f363e72ea5d7c982129a8d7","sources/base/BUILDING.md":"3ab9f5217fcd764760c83f2ff3bbf4cc4f76a040","sources/base/scripts/test_vendor.py":"ef707fa043ecd949d3fb95d4fe3d1c604f232dca","sources/base/vendor/gpui-fast/Cargo.toml":"749472da58cfd94c409b86c83b6e9d81bff72418","sources/base/vendor/gpui-fast/Cargo.lock":"e364cf385fd3a93dded1b5a05169f5bf2ba5fd9b","sources/base/vendor/gpui-fast/src/scene.rs":"0aebf9e25c73cef178920e52c3673548472120e0","sources/base/vendor/gpui-fast/src/fast/scene.rs":"4815bd27cc081e797c111f29230265da99237218","sources/base/vendor/gpui-fast/src/fast/layers/scene.rs":"e82467241faee69750297a8453c231d0da6c9f6c","sources/base/vendor/gpui-fast/src/fast/rounded_clip_scene.rs":"6e9d93ad39dffecf4a3e4286190fe97ecc5ac8dc","sources/base/vendor/gpui-fast/src/fast/rounded_clip.rs":"6f8048fae7379d07dc9f75ddf8d8981b38cfc109","sources/base/vendor/gpui-fast/src/fast/layers/paint.rs":"44e8cfbaaf6c488c8dd12ff66ef7adf6d4f2147b","sources/base/vendor/gpui-fast/src/fast/layers/overlay.rs":"bd49ab07ba92a0e7a2dae4666ab0208e77573ff9","sources/base/vendor/gpui-fast/src/fast/layers/mod.rs":"c5dc4fb358098241cd7b6a49bf5188a8217af9c0","sources/base/vendor/gpui-fast/src/fast/layers/policy.rs":"f37b86dd0a68592a413d4af1a48f074b34bf330f","sources/base/vendor/gpui-fast/src/geometry.rs":"26ff5952466fd68d541efdbe5ce3d10265e6c1c9","sources/base/vendor/gpui-fast/src/color.rs":"774f20e6f94ec9fc8a3ad38cdd32aac5e94d7eed","sources/base/vendor/gpui-fast/src/platform.rs":"061f9c337979bf3131c33b006f91959c02e2a92a","sources/base/vendor/gpui-fast/src/window.rs":"e0454a91297fe0a9dd7d204f6b701236e8843465","sources/base/vendor/gpui-fast/src/window/native_view.rs":"337ea6903b5d88cb37de6289c705891f899b8ac1","sources/base/src/ui/settings/providers/picker.rs":"d00176a8cd0d7fc13f5f5bac01ce6e1d3371dcd0","sources/base/src/ui/settings/frame.rs":"b12adf9685b34096ee4c720cdcc3d0137b463244","sources/base/src/ui/extensions/declarative/code_block.rs":"bd9910f0bea3281143b806281beaf73ab7ef6b7f","sources/base/src/ui/kit/frame.rs":"f6f81756b5f2eeabcbbc04a04f7104ea0085bb36"}
AFTER_BLOBS={"sources/after/vendor/gpui-fast/src/fast/layers/scene.rs":"431a8134b10912b3a5b0f6aaa7c8c69942de2a9e","sources/after/vendor/gpui-fast/src/fast/scene.rs":"b9dd9beb2336e46078bf4cd874c7d7b24a594891"}
EFFECTIVE={"immutable-layer-scratch-phase@0.1.0":[],"rustix@1.1.5":["alloc","default","std","time"],"bitflags@2.13.2":["std"],"linux-raw-sys@0.12.1":["auxvec","elf","errno","general","ioctl","no_std"]}
EXPECTED_KINDS={ROOT:[["bin"]],"rustix@1.1.5":[["custom-build"],["lib"]],"bitflags@2.13.2":[["lib"]],"linux-raw-sys@0.12.1":[["lib"]]}
ARCHIVES="desktop-gpui-dispatch-hit-test-witness-v1-1-archives"
CONFIG='[source.crates-io]\nreplace-with = "phase-vendored"\n[source.phase-vendored]\ndirectory = "vendor"\n[net]\noffline = true\n'
M = 1024 * 1024
def fail(msg):
    raise RuntimeError(msg)
def sha(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
def digest(b):
    return hashlib.sha256(b).hexdigest()
def git_blob(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
def check(p, expected):
    if Path(p).is_symlink() or sha(p) != expected:
        fail("identity mismatch: " + str(p))
# Exact, previously audited unreaped-leader supervisor. The GPUI caller
# retains the original pipe-based combined log budget and does not use a
# per-file size cap on compiler outputs.
check("phase_supervision.py",SUPERVISION)
spec=importlib.util.spec_from_file_location("gpui_phase_supervision",HERE/"phase_supervision.py")
sup=importlib.util.module_from_spec(spec)
spec.loader.exec_module(sup)
if Path(sup.__file__).resolve()!=HERE/"phase_supervision.py":fail("supervisor path")
def write_new(path, data):
    with Path(path).open("xb") as f:
        f.write(data)
def save(path, obj):
    write_new(path, (json.dumps(obj, indent=2) + "\n").encode())
def resources():
    memory=next(int(l.split()[1])*1024 for l in Path("/proc/meminfo").read_text().splitlines()
                if l.startswith("MemAvailable:"))
    candidates=set()
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        _,controllers,rel=line.split(":",2)
        if not controllers:
            root=Path("/sys/fs/cgroup");names=("memory.max","memory.current")
        elif "memory" in controllers.split(","):
            root=Path("/sys/fs/cgroup/memory");names=("memory.limit_in_bytes","memory.usage_in_bytes")
        else:
            continue
        root=root.resolve()
        cur=(root/rel.lstrip("/")).resolve()
        if not cur.is_relative_to(root):
            fail("cgroup escaped mount root")
        candidates.add((root,*names))
        while cur!=root:
            candidates.add((cur,*names))
            cur=cur.parent
    for path,limit_name,current_name in candidates:
        limit,current=path/limit_name,path/current_name
        if not limit.is_file() or not current.is_file():
            continue
        text=limit.read_text().strip()
        if text=="max":
            continue
        cap,used=int(text),int(current.read_text().strip())
        if cap<0 or used<0:
            fail("invalid cgroup resource fields")
        memory=min(memory,max(0,cap-used))
    return {"workspace":shutil.disk_usage(HERE).free,"tmp":shutil.disk_usage("/tmp").free,"mem":memory}
def admission():
    r = resources()
    if r["workspace"] < 2048*M or r["tmp"] < 512*M or r["mem"] < 3072*M:
        fail("resource admission: " + str(r))
    return r
def private_env(tool=None,home=None,tmp=None):
    # Allowlist, not a filtered copy: no inherited credentials, wrappers,
    # compiler/linker flags or ambient Cargo configuration.
    home=Path(home or HERE/"home").resolve()
    tmp=Path(tmp or HERE/"tmp").resolve()
    path="/usr/bin:/bin"
    if tool is not None:
        path=str(Path(tool).resolve())+os.pathsep+path
    env={"PATH":path,"HOME":str(home),"TMPDIR":str(tmp),"LC_ALL":"C","LANG":"C","TZ":"UTC",
         "XDG_CACHE_HOME":str(home/"cache"),"XDG_CONFIG_HOME":str(home/"config")}
    if tool is not None:
        tool=Path(tool).resolve()
        env.update(RUSTC=str(tool/"rustc"),CARGO_HOME=str(HERE/"cargo-home"),
                   CARGO_TARGET_DIR=str(HERE/"target"),CARGO_BUILD_JOBS="1",
                   CARGO_INCREMENTAL="0",CARGO_NET_OFFLINE="true",CARGO_TERM_COLOR="never")
    return env
def no_competitors():
    commands=set(subprocess.check_output(["/usr/bin/ps","-eo","comm="],text=True,
                                         env={"PATH":"/usr/bin:/bin","LC_ALL":"C"}).split())
    if commands & {"cargo","rustc","ld.lld","rust-lld","cc1","cc1plus","clang","gcc","ld","zig",
                   "dispatch-hit-te","fixture-system","immutable-layer","immutable_layer","catalog-admissi","catalog_admissi","archive-phase","archive_phase","phase-system","phase_system"}:
        fail("competing compiler/fixture")
_interrupt=None
_critical=False
def interrupted(sig, frame):
    global _interrupt
    _interrupt=sig
    if not _critical:
        raise InterruptedError(f"outer signal {sig}")
def supervise(name,argv,out,err,deadline,env,minima,records,cap):
    """Bound own child pipes, preserve the unreaped session leader through
    cleanup, and never claim a successful step with surviving descendants."""
    global _critical
    begin=time.monotonic();stop=None;rc=None;proc=None;written=0;cleanup=None
    selector=selectors.DefaultSelector()
    def sample():
        # A delivered signal is deferred while this process owns a child.
        # Stop the same owned process group at the next polling point.
        if _interrupt is not None:
            return "outer-signal"
        now=resources()
        for k,v in now.items():
            minima[k]=min(minima[k],v)
        if now["workspace"]<1024*M or now["tmp"]<512*M or now["mem"]<2048*M:
            return "resource-reserve"
        if time.monotonic()-begin>deadline:
            return "timeout"
        return None
    # Continuous critical interval: no signal handler can raise between
    # Popen and the final reap, including entry into the finally block.
    _critical=True
    try:
        with Path(out).open("xb") as stdout,Path(err).open("xb") as stderr:
            if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
            proc=subprocess.Popen(argv,cwd=HERE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                  env=env,start_new_session=True,bufsize=0)
            if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
            for stream,file in ((proc.stdout,stdout),(proc.stderr,stderr)):
                os.set_blocking(stream.fileno(),False)
                selector.register(stream,selectors.EVENT_READ,file)
            while selector.get_map() or not sup.leader_exited(proc):
                stop=sample()
                if stop is not None:break
                for key,_ in selector.select(timeout=0.2):
                    try:
                        data=os.read(key.fileobj.fileno(),65536)
                    except BlockingIOError:
                        continue
                    if not data:
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                        continue
                    remaining=cap-written
                    if len(data)>remaining:
                        if remaining>0:key.data.write(data[:remaining])
                        written+=max(0,remaining);stop="log-budget";break
                    key.data.write(data);written+=len(data)
                if stop is not None:break
            stop=stop or sample()
    finally:
        # Still critical from before Popen. Only clear after cleanup/reap.
        try:
            if proc is not None:
                # Even a naturally exited leader is not reaped yet. Kill only
                # its own reserved PGID; verify no live members and reap once.
                cleanup=sup.cleanup_group(proc)
                rc=cleanup["leader_rc"]
                if cleanup["inspection_errors"] or cleanup["kill_errors"] or cleanup["live_after"]:
                    stop=stop or "own-group-cleanup"
                elif cleanup["live_before"] and stop is None and _interrupt is None:
                    stop="unexpected-live-descendants"
        finally:
            if proc is not None:
                for stream in (proc.stdout,proc.stderr):
                    if stream is not None and not stream.closed:stream.close()
            selector.close()
            records.append({"step":name,"argv":[str(x) for x in argv],"exit":rc,"stop":stop,
                            "seconds":time.monotonic()-begin,"log_bytes":written,"log_cap":cap,
                            "own_group_cleanup":cleanup,"outer_signal":_interrupt})
            _critical=False
    if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
    if rc!=0 or stop is not None:
        fail("supervised phase failed "+name+":"+str(stop))

def stage(materialization_sha):
    check("materialization.json",materialization_sha)
    m=json.loads(Path("materialization.json").read_text())
    if (m["base"],m["product_sha256"],m["fixture_sha256"],m["strict_hunks"])!=(BASE,PRODUCT,FIXTURE,2):
        fail("source stage identity")
    expected=set(BASE_BLOBS)|set(AFTER_BLOBS)|{"src/main.rs","Cargo.toml","pins.json","phase.py","run.py","phase_supervision.py","sources/candidate.patch"}
    if set(m["files"])!=expected:fail("source file set")
    if any(x.is_symlink() for root in ("src","sources") for x in Path(root).rglob("*")):
        fail("source symlink")
    if set(x.name for x in Path("src").iterdir())!={"main.rs"}:
        fail("unexpected fixture source")
    if {str(x) for x in Path("sources").rglob("*") if x.is_file()}!={x for x in expected if x.startswith("sources/")}:
        fail("unexpected proof source")
    for path,e in m["files"].items():
        check(path,e["sha256"])
        b=Path(path).read_bytes()
        if len(b)!=e["bytes"] or git_blob(b)!=e["git_blob"]:
            fail("source byte identity "+path)
        if path in BASE_BLOBS and git_blob(b)!=BASE_BLOBS[path]:fail("base blob "+path)
        if path in AFTER_BLOBS and git_blob(b)!=AFTER_BLOBS[path]:fail("after blob "+path)
    for path,h in (("src/main.rs",FIXTURE),("Cargo.toml",CARGO),("pins.json",PINS),("phase_supervision.py",SUPERVISION),("sources/candidate.patch",PRODUCT)):
        check(path,h)
    p=json.loads(Path("pins.json").read_text())
    lock_path=Path("sources/base/Cargo.lock")
    lock=tomllib.loads(lock_path.read_text())
    if p["base"]!=BASE or git_blob(lock_path.read_bytes())!=p["root_lock"]:
        fail("production lock authority")
    authority={(q["name"],q["version"]):q.get("checksum") for q in lock["package"]}
    pins={q["name"]+"@"+q["version"]:q for q in p["packages"]}
    if len(pins)!=7 or any(authority.get((q["name"],q["version"]))!=q["sha256"] for q in pins.values()):
        fail("actual production Cargo.lock pin mismatch")
    if p["effective_tree"]!=EFFECTIVE or len(p["cases"])!=19:
        fail("phase plan identity")
    if Path("build.rs").exists() or Path("build.rs").is_symlink():
        fail("unexpected root build.rs")
    for parent in HERE.parents:
        if any((parent/".cargo"/n).exists() or (parent/".cargo"/n).is_symlink() for n in ("config","config.toml")):
            fail("ambient ancestor Cargo configuration")
    return m,p,pins

def metadata_features(path):
    md=json.loads(Path(path).read_text())
    pkg={q["id"]:q["name"]+"@"+q["version"] for q in md["packages"]}
    nodes={pkg[n["id"]]:n for n in md["resolve"]["nodes"]}
    if len(nodes)!=len(md["resolve"]["nodes"]):
        fail("ambiguous metadata package identities")
    return md,pkg,{key:sorted(n["features"]) for key,n in nodes.items()}

def effective_tree_features(path):
    tree={}
    for line in Path(path).read_text().splitlines():
        line=line.strip()
        if not line or line in ("[build-dependencies]","[dev-dependencies]"):
            continue
        match=re.fullmatch(r"([A-Za-z0-9_-]+) v([0-9][A-Za-z0-9.+-]*)(?: \([^)]*\))?\|([A-Za-z0-9_,./ -]*)",line)
        if not match:
            fail("unparsed feature tree line "+line)
        key=match[1]+"@"+match[2]
        values=sorted(x.strip() for x in match[3].split(",") if x.strip())
        if key in tree and tree[key]!=values:
            fail("tree feature variance "+key)
        tree[key]=values
    return tree


def lock_proof(pins):
    lock=tomllib.loads(Path("Cargo.lock").read_text())["package"]
    by={q["name"]+"@"+q["version"]:q for q in lock}
    if len(by)!=len(lock) or set(by)!=(set(pins)|{ROOT}):fail("lock closure")
    if by[ROOT].get("dependencies")!=["rustix"] or by[ROOT].get("source") is not None:
        fail("lock root identity")
    for key,q in pins.items():
        row=by[key]
        if row.get("source")!="registry+https://github.com/rust-lang/crates.io-index" or row.get("checksum")!=q["sha256"]:
            fail("non-pinned lock row "+key)
        if sorted(row.get("dependencies",[]))!=sorted(q["dependencies"]):
            fail("lock dependency edge "+key)
    return {"sha256":sha("Cargo.lock"),"packages":sorted(pins)}

def resolver_proof(p,pins):
    md,pkg,features=metadata_features("metadata.json")
    if md.get("workspace_root")!=str(HERE) or md.get("target_directory")!=str(HERE/"target"):
        fail("metadata alternate workspace/target")
    if not set(pkg.values())<=(set(pins)|{ROOT}):fail("metadata unexpected package")
    for q in md["packages"]:
        key=pkg[q["id"]]
        path=Path(q["manifest_path"]).resolve()
        if key==ROOT:
            if q.get("source") is not None or path!=HERE/"Cargo.toml":fail("metadata root")
        else:
            pin=pins[key];stem=pin["name"]+"-"+pin["version"]
            if q.get("source")!="registry+https://github.com/rust-lang/crates.io-index" or path!=HERE/"vendor"/stem/"Cargo.toml":
                fail("metadata non-vendored source "+key)
    tree=effective_tree_features("tree.log")
    if tree!=EFFECTIVE:fail("effective Cargo feature tree "+str(tree))
    if any(features.get(k)!=v for k,v in EFFECTIVE.items()):
        fail("metadata effective features")
    # Cargo metadata's host-filtered union can include raw-backend fallback
    # libc/errno nodes even though the normal/build x86_64 Linux tree cannot.
    # Only the archive-authenticated source feature subsets below are legal;
    # they are recorded separately and must never appear in compiler artifacts.
    extras={k:v for k,v in features.items() if k not in EFFECTIVE}
    for k,v in extras.items():
        if k not in p["metadata_only_allowed"] or v not in p["metadata_only_allowed"][k]:
            fail("unreviewed metadata-only feature union "+str(extras))
    return md,pkg,features,tree,extras

def archive_contents(archives,q):
    stem=q["name"]+"-"+q["version"]
    archive=archives/(stem+".crate")
    if not archive.is_file() or archive.is_symlink() or archive.stat().st_size!=q["bytes"] or q["bytes"]>32*M:
        fail("missing/wrong archive "+stem)
    raw=archive.read_bytes()
    if digest(raw)!=q["sha256"]:fail("archive checksum "+stem)
    files={};total=0
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as t:
        for entry in t:
            name=PurePosixPath(entry.name);parts=name.parts
            if not parts or name.is_absolute() or parts[0]!=stem or any(x in (".","..","") for x in parts):
                fail("unsafe tar name")
            if entry.isdir():continue
            if not entry.isfile() or len(parts)<2 or entry.size<0:
                fail("nonregular tar entry")
            rel="/".join(parts[1:])
            if rel in files or rel==".cargo-checksum.json":fail("duplicate tar member")
            total+=entry.size
            if total>128*M:fail("archive extraction budget")
            f=t.extractfile(entry);data=f.read(entry.size+1) if f else b""
            if len(data)!=entry.size:fail("truncated archive")
            files[rel]=data
    package=tomllib.loads(files["Cargo.toml"].decode())["package"]
    if (package["name"],package["version"])!=(q["name"],q["version"]):
        fail("normalized package identity")
    sums={"files":{name:digest(data) for name,data in sorted(files.items())},"package":q["sha256"]}
    rec={"archive_sha256":q["sha256"],"archive_bytes":len(raw),"cargo_toml_sha256":digest(files["Cargo.toml"]),
         "files":len(files),"extracted_bytes":total}
    return stem,files,sums,rec

def archive_path(path):
    src=Path(path)
    if src.is_symlink():fail("archive directory symlink")
    src=src.resolve()
    if src!=HERE.parent/ARCHIVES or not src.is_dir():fail("wrong authenticated archive directory")
    return src

def vendor(archives,materialization_sha):
    _,_,pins=stage(materialization_sha);no_competitors();admission()
    if any(Path(n).exists() or Path(n).is_symlink() for n in ("vendor",".cargo","vendor-manifest.json","Cargo.lock","target")):
        fail("not a fresh vendor stage")
    archives=archive_path(archives);prepared={};manifest={};total=0
    for q in pins.values():
        admission()
        stem,files,sums,rec=archive_contents(archives,q)
        total+=rec["extracted_bytes"]
        if total>256*M:fail("total vendor budget")
        prepared[stem]=(files,sums);manifest[stem]=rec
    # Authenticate all archives before any source write.
    Path("vendor").mkdir()
    for stem,(files,sums) in prepared.items():
        admission()
        root=Path("vendor")/stem;root.mkdir()
        for rel,data in files.items():
            out=root/rel;out.parent.mkdir(parents=True,exist_ok=True);write_new(out,data)
        save(root/".cargo-checksum.json",sums)
        manifest[stem]["checksum_file_sha256"]=sha(root/".cargo-checksum.json")
    Path(".cargo").mkdir();write_new(".cargo/config.toml",CONFIG.encode())
    save("vendor-manifest.json",{"base":BASE,"pins_sha256":PINS,"materialization_sha256":materialization_sha,
            "archive_dir":str(archives),"crates":manifest,"config_sha256":digest(CONFIG.encode())})
    receipt=sha("vendor-manifest.json")
    verify_vendor(pins,materialization_sha,receipt)
    print(json.dumps({"status":"vendor-only","crates":len(manifest),"bytes":total,"receipt_sha256":receipt}))

def verify_vendor(pins,materialization_sha,vendor_sha):
    check("vendor-manifest.json",vendor_sha)
    v=json.loads(Path("vendor-manifest.json").read_text())
    archives=archive_path(v["archive_dir"])
    if (v["base"],v["pins_sha256"],v["materialization_sha256"])!=(BASE,PINS,materialization_sha):
        fail("vendor receipt identity")
    if Path(".cargo").is_symlink() or set(x.name for x in Path(".cargo").iterdir())!={"config.toml"}:
        fail("alternate Cargo config")
    check(".cargo/config.toml",digest(CONFIG.encode()))
    if v["config_sha256"]!=digest(CONFIG.encode()) or Path(".cargo/config.toml").read_text()!=CONFIG:
        fail("vendor config")
    stems={q["name"]+"-"+q["version"] for q in pins.values()}
    if Path("vendor").is_symlink() or set(x.name for x in Path("vendor").iterdir())!=stems or set(v["crates"])!=stems:
        fail("vendor closure")
    total=0
    for q in pins.values():
        now=resources()
        if now["workspace"]<1024*M or now["tmp"]<512*M or now["mem"]<2048*M:fail("vendor proof resource reserve")
        stem,files,sums,rec=archive_contents(archives,q);total+=rec["extracted_bytes"]
        if total>256*M:fail("total vendor proof budget")
        root=Path("vendor")/stem;c=root/".cargo-checksum.json";held=v["crates"][stem]
        if root.is_symlink() or any(x.is_symlink() for x in root.rglob("*")):fail("vendor symlink")
        if any(held.get(k)!=z for k,z in rec.items()):fail("vendor archive receipt mismatch")
        check(c,held["checksum_file_sha256"])
        if json.loads(c.read_text())!=sums:fail("vendor checksum map")
        actual={str(x.relative_to(root)) for x in root.rglob("*") if x.is_file() and x!=c}
        if actual!=set(files):fail("vendor file set")
        for rel,data in files.items():
            if (root/rel).read_bytes()!=data:fail("vendor byte change "+stem+"/"+rel)

def compiler_proof(pkg):
    records=[];artifacts={};files={};root_artifact=None;finished=[];scripts=[]
    for line in Path("build.jsonl").read_text().splitlines():
        # No -vv: exact JSON Cargo messages only. Any unknown stdout fails.
        if not line.startswith("{"):fail("non-JSON compiler stdout")
        q=json.loads(line);reason=q.get("reason");records.append(reason)
        if reason=="build-finished":finished.append(q.get("success"))
        elif reason=="compiler-message":
            if q["message"]["level"]=="error":fail("compiler error in successful output")
        elif reason=="build-script-executed":
            key=pkg[q["package_id"]];scripts.append(key)
            if key!="rustix@1.1.5" or not Path(q["out_dir"]).resolve().is_relative_to(HERE/"target"):
                fail("unexpected build script")
            if q.get("linked_libs") or q.get("linked_paths") or q.get("env"):
                fail("unexpected rustix build-script links/env")
            expected_cfgs=["lower_upper_exp_for_non_zero","rustc_diagnostics","linux_raw_dep","linux_raw","linux_like","linux_kernel"]
            if sorted(q.get("cfgs",[]))!=sorted(expected_cfgs):fail("unexpected rustix effective backend cfgs")
        elif reason=="compiler-artifact":
            key=pkg[q["package_id"]]
            if key not in EFFECTIVE or sorted(q["features"])!=EFFECTIVE[key] or q["fresh"]:
                fail("compiler artifact features/fresh "+key)
            artifacts.setdefault(key,[]).append({"kind":q["target"]["kind"],"features":q["features"],"profile":q["profile"]})
            for name in q["filenames"]:
                path=Path(name)
                if path.is_symlink():fail("artifact symlink")
                path=path.resolve()
                rel=str(path.relative_to(HERE))
                if not path.is_relative_to(HERE/"target") or not path.is_file():fail("artifact path")
                files[rel]={"sha256":sha(path),"bytes":path.stat().st_size}
            if key==ROOT and q.get("executable"):
                if root_artifact is not None:fail("duplicate root executable")
                root_artifact=q
        else:fail("unexpected Cargo record "+str(reason))
    if finished!=[True] or scripts!=["rustix@1.1.5"] or root_artifact is None:
        fail("Cargo finish/build script set")
    if set(artifacts)!=set(EFFECTIVE) or {k:sorted(x["kind"] for x in v) for k,v in artifacts.items()}!=EXPECTED_KINDS:
        fail("actual artifact set")
    prof=root_artifact["profile"]
    if prof["opt_level"]!="s" or prof["debug_assertions"] or prof["overflow_checks"] or prof["test"]:
        fail("fixture release profile")
    elf=Path(root_artifact["executable"]).resolve()
    if elf!=HERE/"target/release/immutable-layer-scratch-phase":fail("ELF path")
    with elf.open("rb") as f:
        if f.read(4)!=b"\x7fELF":fail("not ELF")
    return artifacts,files,{"path":str(elf.relative_to(HERE)),"sha256":sha(elf),"bytes":elf.stat().st_size},records

LOGS=("lock.log","lock.stderr","metadata.json","metadata.stderr","tree.log","tree.stderr","build.jsonl","build.stderr","symbols.txt","symbols.stderr","disassembly.txt","disassembly.stderr")
def compile_stage(tool_dir,materialization_sha,vendor_sha):
    if (materialization_sha,vendor_sha)!=(ACTUAL_SOURCE_RECEIPT,ACTUAL_VENDOR_RECEIPT):
        fail("external guard requires exact existing source/vendor receipts")
    m,p,pins=stage(materialization_sha);verify_vendor(pins,materialization_sha,vendor_sha)
    no_competitors();initial=admission()
    if any(Path(n).exists() or Path(n).is_symlink() for n in ("Cargo.lock","target","cargo-home","tmp","home","build-receipt.json",*LOGS)):
        fail("not fresh compile stage")
    tool=Path(tool_dir).resolve()
    cargo,rustc=tool/"cargo",tool/"rustc"
    for n in ("cargo-home","tmp","home"):Path(n).mkdir()
    env=private_env(tool)
    rv=subprocess.check_output([rustc,"-Vv"],env=env,text=True,timeout=5)
    cv=subprocess.check_output([cargo,"-Vv"],env=env,text=True,timeout=5)
    if ("commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf" not in rv or
        "host: x86_64-unknown-linux-gnu" not in rv or
        "commit-hash: 3acc79c0c841844675bc53a605922dbfc441e750" not in cv):
        fail("unexpected toolchain")
    minima,records=dict(initial),[]
    receipt={"status":"incomplete","base":BASE,"product_sha256":PRODUCT,"fixture_sha256":FIXTURE,"pins_sha256":PINS,
        "guard_revision":GUARD_REVISION,"guard_phase_sha256":sha(GUARD/"phase.py"),"guard_run_sha256":sha(GUARD/"run.py"),
        "supervision_sha256":SUPERVISION,"materialization_sha256":materialization_sha,"vendor_manifest_sha256":vendor_sha,
        "rustc":rv,"cargo":cv,"initial_resources":initial,"resource_minima":minima,"records":records}
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
    def execute(name,argv,out,err,seconds,cap):
        return supervise(name,argv,out,err,seconds,env,minima,records,cap)
    try:
        execute("lock",[cargo,"generate-lockfile","--offline"],"lock.log","lock.stderr",90,2*M)
        receipt["lock"]=lock_proof(pins)
        execute("metadata",[cargo,"metadata","--locked","--offline","--format-version","1","--filter-platform","x86_64-unknown-linux-gnu"],
                "metadata.json","metadata.stderr",60,16*M)
        execute("tree",[cargo,"tree","--locked","--offline","--target","x86_64-unknown-linux-gnu","--edges","normal,build",
                        "--prefix","none","--no-dedupe","--format","{p}|{f}"],"tree.log","tree.stderr",60,2*M)
        check("Cargo.lock",receipt["lock"]["sha256"])
        _,pkg,features,tree,extras=resolver_proof(p,pins)
        receipt.update(metadata_features=features,tree_features=tree,metadata_only_features=extras)
        execute("release",[cargo,"build","--release","--locked","--offline","--jobs","1","--message-format=json-render-diagnostics"],
                "build.jsonl","build.stderr",360,32*M)
        check("Cargo.lock",receipt["lock"]["sha256"])
        artifacts,files,elf,event_kinds=compiler_proof(pkg)
        receipt.update(artifact_features=artifacts,artifact_files=files,elf=elf,compiler_events=event_kinds)
        execute("symbols",["/usr/bin/nm","-C","-S","--defined-only",elf["path"]],"symbols.txt","symbols.stderr",30,2*M)
        execute("disassembly",["/usr/bin/objdump","-d","-C",elf["path"]],"disassembly.txt","disassembly.stderr",30,8*M)
        if any(Path(n).stat().st_size for n in ("symbols.stderr","disassembly.stderr")) or not all(Path(n).stat().st_size for n in ("symbols.txt","disassembly.txt")):
            fail("compiler diagnostic output")
        if stage(materialization_sha)!=(m,p,pins):fail("source changed")
        check(GUARD/"phase.py",receipt["guard_phase_sha256"]);check(GUARD/"run.py",receipt["guard_run_sha256"])
        verify_vendor(pins,materialization_sha,vendor_sha)
        if lock_proof(pins)!=receipt["lock"]:fail("lock changed")
        _,pkg2,features2,tree2,extras2=resolver_proof(p,pins)
        if (pkg2,features2,tree2,extras2)!=(pkg,features,tree,extras):fail("resolver changed")
        if compiler_proof(pkg)!=(artifacts,files,elf,event_kinds):fail("artifact changed")
        now=resources()
        if now["workspace"]<1024*M or now["tmp"]<512*M or now["mem"]<2048*M:
            fail("post-build resource reserve")
        receipt.update(status="complete")
    except BaseException as exc:
        receipt["status"]="failed";receipt["error"]=repr(exc);raise
    finally:
        receipt["logs"]={n:{"sha256":sha(n),"bytes":Path(n).stat().st_size} for n in LOGS if Path(n).is_file()}
        save("build-receipt.json",receipt)
    print(json.dumps({"status":"link-only-done","elf":receipt["elf"],"receipt_sha256":sha("build-receipt.json")}))

if __name__=="__main__":
    if len(sys.argv)==5 and sys.argv[1]=="--explicit-compile-grant":
        compile_stage(sys.argv[2],sys.argv[3],sys.argv[4])
    else:
        fail("additive guard accepts only explicit compile grant on existing source/vendor stage")
