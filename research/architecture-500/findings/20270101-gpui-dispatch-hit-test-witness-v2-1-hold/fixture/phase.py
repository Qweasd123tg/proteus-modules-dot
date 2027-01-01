#!/usr/bin/env python3
"""Source-only vendor admission or separately granted serial fixture compile."""
import hashlib, importlib.util, io, json, os, re, selectors, shutil, signal, subprocess, sys, tarfile, time, tomllib
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
assert HERE.name == "desktop-gpui-dispatch-hit-test-witness-v2-1-phase-20270101"
assert sys.dont_write_bytecode,"invoke python3 -B"
ROOT = "dispatch-hit-test-phase@0.1.0"
BASE = "0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6"
PIN_BASE = "d8be13bd603ce4307ec108d38172403882690790"
PRIOR_PRODUCT = "f7bceb03db73c934f28c5e6eb8ac2b6a9bab1fd6f83ed504841bca0d95ff61a8"
PRODUCT = "8feef32d0151d01c3495c64fd2a4297ae83a041510ba1ee6fb156854e7d889b8"
V13_STAGE = "desktop-gpui-dispatch-hit-test-witness-v1-3-phase-20270101"
V13_FIXTURE = "1f299ff5d17295e6c21ec3a2c10515afc09b88872ac133f2dacd35f1b3315ff7"
V2_EVIDENCE = "cac2cdb40574ca1eea17fc799aac1275b306f8072f4230943b0c008906f4fff7"
SUPERVISION = "537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"
PRIOR_FIXTURE = "4192200678697a5463a3440fbb37b388efc950b82b2d1edf0106e7ba721d3a01"
FIXTURE = "abdfe8be3f9c539936db01779a44a8fb3e0435801af12e8df675e57fee8ed8e6"
COMPILE_EVIDENCE = "a98ae31387ca2acdfceec86d243021a4f760330e44219c4d6664973f285d2879"
PINS = "0781ebce1a32246a4956d3b47072f20c581d17e16d95b07979cc248d68d38b77"
EVIDENCE = "687595bf43cc1c873aace96a5e507440877b1ea9c820a2f2a34c62ffea16df9d"
CARGO = "ee7ef3697d64622cac187a12e4287bf55324114a6f8e5f58029c6358c95f23f5"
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
                   "dispatch-hit-te","fixture-system"}:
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
        now=resources()
        for k,v in now.items():
            minima[k]=min(minima[k],v)
        if now["workspace"]<1024*M or now["tmp"]<256*M or now["mem"]<1536*M:
            return "resource-reserve"
        if time.monotonic()-begin>deadline:
            return "timeout"
        return None
    try:
        with Path(out).open("xb") as stdout,Path(err).open("xb") as stderr:
            _critical=True
            try:
                proc=subprocess.Popen(argv,cwd=HERE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                      env=env,start_new_session=True,bufsize=0)
            finally:
                _critical=False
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
        _critical=True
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
def stage():
    m=json.loads(Path("materialization.json").read_text())
    if (m["base"],m["pin_base"],m["product_sha256"],m["fixture_sha256"],m["strict_hunks"])!=(BASE,PIN_BASE,PRODUCT,FIXTURE,13):
        fail("materialization identity")
    immutable={
        "sources/before/window.rs":"e0454a91297fe0a9dd7d204f6b701236e8843465",
        "sources/after/window.rs":"eda70b9627b737fc50094c56bf6f8d753a83362b",
        "sources/before/composition.rs":"d020c420b8ab886570e3855ff7c94e0d0b3f14f9",
        "sources/after/composition.rs":"d3a94fe6b55617f1955a5de72f683319e2c3dd8e",
        "sources/before/outside_press.rs":"bc06298e014275f791ef41e1f97e820b951ac111",
        "sources/after/outside_press.rs":"c3cb9ba577d1d7093f0fca5095a43d466eb59668",
        "sources/geometry.rs":"26ff5952466fd68d541efdbe5ce3d10265e6c1c9",
        "sources/pointer.rs":"e870a3271a8387cd2d8aa4ead4b5fa08eb272e53",
        "sources/Desktop.Cargo.lock":"f9bb0e8eaa71a9b40f363e72ea5d7c982129a8d7",
    }
    expected=set(immutable)|{"src/main.rs","Cargo.toml","pins.json","phase.py","run.py","resolver-evidence.json","compile-evidence.json","v2-evidence.json","phase_supervision.py","sources/candidate.patch"}
    if set(m["files"])!=expected:
        fail("source manifest file set")
    for path,e in m["files"].items():
        check(path,e["sha256"])
        b=Path(path).read_bytes()
        if len(b)!=e["bytes"] or git_blob(b)!=e["git_blob"]:
            fail("source byte identity "+path)
        if path in immutable and git_blob(b)!=immutable[path]:
            fail("immutable source identity "+path)
    for path,h in (("src/main.rs",FIXTURE),("Cargo.toml",CARGO),("pins.json",PINS),("resolver-evidence.json",EVIDENCE),("compile-evidence.json",COMPILE_EVIDENCE),("v2-evidence.json",V2_EVIDENCE),("phase_supervision.py",SUPERVISION),("sources/candidate.patch",PRODUCT)):
        check(path,h)
    p=json.loads(Path("pins.json").read_text())
    lock=tomllib.loads(Path("sources/Desktop.Cargo.lock").read_text())
    if p["base"]!=PIN_BASE or git_blob(Path("sources/Desktop.Cargo.lock").read_bytes())!=p["root_lock"]:
        fail("actual production lock identity")
    authority={(q["name"],q["version"]):q.get("checksum") for q in lock["package"]}
    pins={q["name"]+"@"+q["version"]:q for q in p["packages"]}
    if len(pins)!=30 or any(authority.get((q["name"],q["version"]))!=q["sha256"] for q in pins.values()):
        fail("production pin mismatch")
    if set(x.name for x in Path("src").iterdir())!={"main.rs"} or Path("build.rs").exists() or Path("build.rs").is_symlink():
        fail("unexpected fixture source or build script")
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

def resolver_evidence(p):
    # Additive correction only to the host-filtered metadata union. Keep
    # authenticated pin manifest, effective tree and artifact features fixed.
    check("resolver-evidence.json",EVIDENCE)
    e=json.loads(Path("resolver-evidence.json").read_text())
    if (e["base"],e["product_sha256"],e["fixture_sha256"],e["pins_sha256"])!=(PIN_BASE,PRIOR_PRODUCT,PRIOR_FIXTURE,PINS):
        fail("historical resolver evidence identity")
    prior=HERE.parent/e["prior_stage"]
    if not prior.is_dir() or prior.is_symlink() or prior.resolve().parent!=HERE.parent or prior.resolve()==HERE:
        fail("previous failed stage unavailable")
    for name,h in e["prior_files"].items():
        check(prior/name,h)
    old=json.loads((prior/"build-receipt.json").read_text())
    if (old["status"]!="failed" or old["error"]!="RuntimeError('metadata features differ; audit before build')"
        or [(q["step"],q["exit"],q["stop"]) for q in old["records"]]!=[(n,0,None) for n in ("lock","metadata","tree")]
        or (prior/"build.jsonl").exists() or (prior/"target/release/dispatch-hit-test-phase").exists()):
        fail("prior stage was not exact precompiler mismatch")
    artifact={k:sorted(v) for k,v in {**p["expected_artifact_features"],ROOT:[]}.items()}
    old_meta={**artifact,**{k:sorted(v) for k,v in p["expected_metadata_only_features"].items()}}
    actual_meta={**artifact,**{k:sorted(v) for k,v in e["metadata_only_features"].items()}}
    _,_,observed=metadata_features(prior/"metadata.json")
    difference={k:observed.get(k) for k in set(old_meta)|set(observed) if old_meta.get(k)!=observed.get(k)}
    if (difference!={"libc@0.2.190":["default","std"]}
        or observed!=actual_meta or observed!=old["unexpected_metadata"]
        or effective_tree_features(prior/"tree.log")!=artifact):
        fail("observed metadata-only/effective-tree correction")
    if e["expected_lock_sha256"]!=e["prior_files"]["Cargo.lock"]:
        fail("prior actual lock evidence")
    return e,actual_meta,artifact


def cargo_records(path,pkg,tree,e,success):
    # Cargo -vv interleaves authenticated crate build-script chatter with JSON
    # stdout, even with --message-format=json-render-diagnostics. Pin the exact
    # observed directive multiset; reject any unrecognized line or package.
    records=[];verbose=[];finished=[]
    for line in Path(path).read_text().splitlines():
        if line.startswith("{"):
            q=json.loads(line)
            reason=q.get("reason")
            if reason=="build-finished":
                finished.append(q.get("success"))
            elif reason=="compiler-message":
                if success and q["message"]["level"]=="error":
                    fail("error in successful compiler records")
            elif reason not in ("compiler-artifact","build-script-executed"):
                fail("unexpected Cargo record "+str(reason))
            records.append(q)
        else:
            m=re.fullmatch(r"\[([A-Za-z0-9_-]+) ([0-9][A-Za-z0-9.+-]*)\] cargo:[^\r\n]+",line)
            if not m or m[1]+"@"+m[2] not in tree:
                fail("unrecognized verbose Cargo stdout")
            verbose.append(line)
    if (finished!=[success] or len(verbose)!=e["verbose_lines"]
        or digest(("\n".join(sorted(verbose))+"\n").encode())!=e["verbose_sorted_sha256"]):
        fail("Cargo final status/verbose evidence")
    scripts=sorted(pkg[q["package_id"]] for q in records if q["reason"]=="build-script-executed")
    if scripts!=e["prior_build_script_executed"]:
        fail("build-script execution set")
    return records

def compile_evidence(expected_metadata,expected_tree):
    # Separate the observed compiler target graph from the previously verified
    # resolved metadata/tree. The prior fixture failed only on two missing
    # trait imports, after real fresh dependency artifact emission.
    check("compile-evidence.json",COMPILE_EVIDENCE)
    e=json.loads(Path("compile-evidence.json").read_text())
    if (e["base"],e["product_sha256"],e["prior_fixture_sha256"],e["pins_sha256"])!=(PIN_BASE,PRIOR_PRODUCT,PRIOR_FIXTURE,PINS):
        fail("historical compile evidence identity")
    prior=HERE.parent/e["prior_stage"]
    if not prior.is_dir() or prior.is_symlink() or prior.resolve().parent!=HERE.parent or prior.resolve()==HERE:
        fail("previous failed compile stage unavailable")
    for name,h in e["prior_files"].items():
        check(prior/name,h)
    old=json.loads((prior/"build-receipt.json").read_text())
    if (old["status"]!="failed" or old["error"]!="RuntimeError('supervised phase failed release:None')"
        or old["fixture_sha256"]!=PRIOR_FIXTURE or old["product_sha256"]!=PRIOR_PRODUCT or old["pins_sha256"]!=PINS
        or old["resolver_evidence_sha256"]!=EVIDENCE
        or [(q["step"],q["exit"],q["stop"]) for q in old["records"]]!=[("lock",0,None),("metadata",0,None),("tree",0,None),("release",101,None)]
        or (prior/"target/release/dispatch-hit-test-phase").exists() or "elf" in old):
        fail("prior failed release receipt")
    if old["lock"]["sha256"]!=e["expected_lock_sha256"] or e["expected_lock_sha256"]!=e["prior_files"]["Cargo.lock"]:
        fail("prior compile lock evidence")
    for name,r in old["logs"].items():
        check(prior/name,r["sha256"])
        if (prior/name).stat().st_size!=r["bytes"]:
            fail("prior compiler log size")
    diagnostics=[list(v) for v in re.findall(r"^error\[([A-Z0-9]+)\]: (.+)$",(prior/"build.stderr").read_text(),re.M)]
    if diagnostics!=e["diagnostics"] or diagnostics!=[["E0404","cannot find trait "+chr(96)+"Debug"+chr(96)+" in this scope"]]*2:
        fail("prior fixture diagnostic changed")
    delta=e["fixture_delta"]
    before=(prior/"src/main.rs").read_text()
    # Historical V1.2→V1.3 correction remains exact; V2 is separate.
    check(HERE.parent/V13_STAGE/"src/main.rs",V13_FIXTURE)
    after=(HERE.parent/V13_STAGE/"src/main.rs").read_text()
    if (delta!={"old":"        use derive_more::Deref;\n","new":"        use derive_more::Deref;\n        use std::fmt::Debug;\n","occurrences":2}
        or before.count(delta["old"])!=2 or before.replace(delta["old"],delta["new"])!=after
        or after.replace(delta["new"],delta["old"])!=before):
        fail("fixture correction not exactly two imports")
    md,pkg,meta=metadata_features(prior/"metadata.json")
    if meta!=expected_metadata or old["metadata_features"]!=expected_metadata or effective_tree_features(prior/"tree.log")!=expected_tree or old["tree_features"]!=expected_tree:
        fail("prior actual resolver graph")
    events=cargo_records(prior/"build.jsonl",pkg,expected_tree,e,False)
    prior_art,prior_kinds={},{}
    for q in events:
        if q["reason"]!="compiler-artifact":continue
        key=pkg[q["package_id"]]
        if key==ROOT or key not in expected_tree or sorted(q["features"])!=expected_tree[key] or q["fresh"]:
            fail("prior actual compiler artifact")
        prior_art[key]=sorted(q["features"])
        prior_kinds.setdefault(key,[]).append(q["target"]["kind"])
    if (prior_art!=e["prior_compiler_artifact_features"] or len(prior_art)!=17
        or {k:sorted(v) for k,v in prior_kinds.items()}!=e["prior_compiler_artifact_kinds"]):
        fail("prior actual compiled dependency closure")
    missing={k:v for k,v in expected_tree.items() if k not in prior_art and k!=ROOT}
    if missing!=e["tree_only_no_artifacts"] or set(missing)!={"rustc_version@0.4.1","semver@1.0.28"}:
        fail("unexplained tree-only dependencies")
    # Cargo tree lists declared build dependencies even where the normalized
    # crate has build=false, no custom-build target, and no compiler unit.
    # The two resolved packages have no other incoming active edges.
    by_key={pkg[q["id"]]:q for q in md["packages"]}
    nodes={pkg[q["id"]]:q for q in md["resolve"]["nodes"]}
    if {q["package"] for q in e["normalized_manifests_no_build_script"]}!={"derive_more-impl@2.1.1","derive_more@2.1.1"}:
        fail("missing no-build target proof")
    for q in e["normalized_manifests_no_build_script"]:
        path=prior/q["file"];check(path,q["sha256"])
        manifest=tomllib.loads(path.read_text())
        if (q["build"] is not False or manifest["package"]["build"] is not False
            or manifest["package"]["name"]+"@"+manifest["package"]["version"]!=q["package"]
            or not any(t["kind"] in (["lib"],["proc-macro"]) for t in by_key[q["package"]]["targets"])
            or any("custom-build" in t["kind"] for t in by_key[q["package"]]["targets"])):
            fail("normalized crate unexpectedly has build script")
        # When fresh vendor files exist, they must be the same authenticated
        # manifests as the prior ones; verify_vendor additionally reopens
        # all genuine checksum-pinned archives.
        if Path("vendor").exists():check(q["file"],q["sha256"])
    incoming={k:[] for k in missing}
    for owner,node in nodes.items():
        for edge in node["deps"]:
            target=pkg[edge["pkg"]]
            if target in incoming:
                incoming[target].append((owner,edge["dep_kinds"]))
    if incoming!={"rustc_version@0.4.1":[("derive_more-impl@2.1.1",[{"kind":"build","target":None}])],
                  "semver@1.0.28":[("rustc_version@0.4.1",[{"kind":None,"target":None}])]}:
        fail("unexpected incoming edge to tree-only build dependency")
    return e,{**prior_art,ROOT:[]}

def prior_success(expected_metadata,expected_tree,build_evidence,expected_artifacts):
    """Re-derive the successful V1.3 closure; never use its ELF for V2."""
    check("v2-evidence.json",V2_EVIDENCE)
    e=json.loads(Path("v2-evidence.json").read_text())
    if (e["base"],e["pin_base"],e["product_sha256"],e["fixture_sha256"],e["prior_product_sha256"],e["prior_fixture_sha256"],e["pins_sha256"],e["prior_stage"])!=(BASE,PIN_BASE,PRODUCT,FIXTURE,PRIOR_PRODUCT,V13_FIXTURE,PINS,V13_STAGE):
        fail("V2 successful predecessor identity")
    prior=HERE.parent/V13_STAGE
    if not prior.is_dir() or prior.is_symlink() or prior.resolve().parent!=HERE.parent:
        fail("successful predecessor unavailable")
    for name,identity in e["prior_files"].items():
        path=prior/name
        if path.stat().st_size!=identity["bytes"]:fail("prior V1.3 file size "+name)
        check(path,identity["sha256"])
    old=json.loads((prior/"build-receipt.json").read_text())
    if (old["status"]!="complete" or old["base"]!=PIN_BASE or old["product_sha256"]!=PRIOR_PRODUCT
        or old["fixture_sha256"]!=V13_FIXTURE or old["pins_sha256"]!=PINS
        or old["resolver_evidence_sha256"]!=EVIDENCE or old["compile_evidence_sha256"]!=COMPILE_EVIDENCE
        or [(r["step"],r["exit"],r["stop"]) for r in old["records"]]!=[(n,0,None) for n in ("lock","metadata","tree","release")]
        or old["lock"]["sha256"]!=e["expected_lock_sha256"]
        or old["metadata_features"]!=expected_metadata or old["tree_features"]!=expected_tree
        or old["tree_only_artifact_features"]!=build_evidence["tree_only_no_artifacts"]
        or old["elf"]!=e["prior_elf"]):
        fail("V1.3 actual successful receipt mismatch")
    prior_phase=json.loads((prior/"results-v1-1/receipt.json").read_text())
    if (prior_phase["status"]!="complete" or prior_phase["elf_sha256"]!=old["elf"]["sha256"]
        or prior_phase["timing_rows"]!=783 or prior_phase["fresh_processes"]!=30
        or e["prior_phase_receipt_sha256"]!=e["prior_files"]["results-v1-1/receipt.json"]["sha256"]):
        fail("V1.3 measured HOLD evidence changed")
    md,pkg,meta=metadata_features(prior/"metadata.json")
    if meta!=expected_metadata or effective_tree_features(prior/"tree.log")!=expected_tree:
        fail("V1.3 rederived features")
    events=cargo_records(prior/"build.jsonl",pkg,expected_tree,build_evidence,True)
    actual={}
    for q in events:
        if q["reason"]!="compiler-artifact":continue
        key=pkg[q["package_id"]]
        if key not in expected_artifacts or q["fresh"] or sorted(q["features"])!=expected_artifacts[key]:
            fail("V1.3 actual compiled unit")
        actual.setdefault(key,[]).append({"kind":q["target"]["kind"],"features":q["features"],"profile":q["profile"]})
    if (actual!=old["artifact_features"] or set(actual)!=set(expected_artifacts)
        or {k:sorted(v["kind"] for v in events) for k,events in actual.items()}!={**build_evidence["prior_compiler_artifact_kinds"],ROOT:[["bin"]]}):
        fail("V1.3 actual artifact closure")
    if (len(old["artifact_files"])!=e["prior_artifact_count"]
        or sum(v["bytes"] for v in old["artifact_files"].values())!=e["prior_artifact_bytes"]):
        fail("V1.3 actual artifact size/count")
    for name,identity in old["artifact_files"].items():
        rel=Path(name)
        if rel.is_absolute() or not rel.is_relative_to("target") or ".." in rel.parts:fail("prior artifact path")
        path=prior/rel
        if path.stat().st_size!=identity["bytes"]:fail("prior artifact size")
        check(path,identity["sha256"])
    elf=prior/old["elf"]["path"]
    if elf.stat().st_size!=old["elf"]["bytes"]:fail("prior ELF size")
    check(elf,old["elf"]["sha256"])
    return e

CONFIG = """[source.crates-io]
replace-with = "phase-vendor"
[source.phase-vendor]
directory = "vendor"
[net]
offline = true
"""

def archive_contents(archives,q):
    stem=q["name"]+"-"+q["version"]
    archive=archives/(stem+".crate")
    if not archive.is_file() or archive.is_symlink() or archive.stat().st_size>32*M:
        fail("missing/oversized archive "+stem)
    raw=archive.read_bytes()
    if digest(raw)!=q["sha256"]:
        fail("archive checksum "+stem)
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
            if rel in files or rel==".cargo-checksum.json":
                fail("duplicate tar member")
            total+=entry.size
            if total>128*M:fail("archive extraction budget")
            f=t.extractfile(entry);data=f.read(entry.size+1) if f else b""
            if len(data)!=entry.size:fail("truncated archive")
            files[rel]=data
    package=tomllib.loads(files["Cargo.toml"].decode())["package"]
    if (package["name"],package["version"])!=(q["name"],q["version"]):
        fail("normalized package identity")
    sums={"files":{name:digest(data) for name,data in sorted(files.items())},"package":q["sha256"]}
    rec={"archive_sha256":q["sha256"],"archive_bytes":len(raw),"index_blob":q["index_blob"],
         "yanked_pinned":q["yanked"],"cargo_toml_sha256":digest(files["Cargo.toml"]),
         "files":len(files),"extracted_bytes":total}
    return stem,files,sums,rec

def vendor(archives):
    _,p,pins=stage();admission()
    _,meta,tree=resolver_evidence(p)
    compile_proof,artifacts=compile_evidence(meta,tree)
    prior_success(meta,tree,compile_proof,artifacts)
    if any(Path(n).exists() for n in ("vendor",".cargo","vendor-manifest.json","Cargo.lock","target")):
        fail("not a fresh vendor stage")
    archives=Path(archives).resolve()
    staged={};manifest={};total=0
    # Authenticate all sources before first write. Preserve exact archive
    # directory in receipt so compile and bench can rederive every file.
    for q in pins.values():
        now=resources()
        if now["workspace"]<1024*M or now["tmp"]<256*M or now["mem"]<1536*M:fail("vendor resource reserve")
        stem,files,sums,rec=archive_contents(archives,q)
        total+=rec["extracted_bytes"]
        if total>256*M:fail("total vendor extraction budget")
        staged[stem]=(files,sums);manifest[stem]=rec
    Path("vendor").mkdir()
    for stem,(files,sums) in staged.items():
        root=Path("vendor")/stem;root.mkdir()
        for rel,data in files.items():
            out=root/rel;out.parent.mkdir(parents=True,exist_ok=True);write_new(out,data)
        save(root/".cargo-checksum.json",sums)
        manifest[stem]["checksum_file_sha256"]=sha(root/".cargo-checksum.json")
    Path(".cargo").mkdir();write_new(".cargo/config.toml",CONFIG.encode())
    save("vendor-manifest.json",{"base":BASE,"pins_sha256":PINS,"archive_dir":str(archives),"crates":manifest,
                                  "config_sha256":digest(CONFIG.encode())})
    verify_vendor(pins)
    if resources()["mem"]<1536*M:fail("post-vendor resources")
    print(json.dumps({"status":"vendor-only","crates":len(manifest),"bytes":total,
                      "receipt_sha256":sha("vendor-manifest.json")}))

def verify_vendor(pins):
    v=json.loads(Path("vendor-manifest.json").read_text())
    archives=Path(v["archive_dir"]).resolve()
    if not archives.is_dir() or v["base"]!=BASE or v["pins_sha256"]!=PINS or Path(".cargo/config.toml").read_text()!=CONFIG:
        fail("vendor receipt/config")
    if Path(".cargo").is_symlink() or set(x.name for x in Path(".cargo").iterdir())!={"config.toml"}:
        fail("alternate Cargo config")
    check(".cargo/config.toml",v["config_sha256"])
    if v["config_sha256"]!=digest(CONFIG.encode()):
        fail("vendor config identity")
    if set(v["crates"])!={q["name"]+"-"+q["version"] for q in pins.values()}:
        fail("vendor closure")
    total=0
    for q in pins.values():
        now=resources()
        if now["workspace"]<1024*M or now["tmp"]<256*M or now["mem"]<1536*M:fail("vendor proof resources")
        # Reopen the genuine checksum-authenticated .crate, not only the
        # locally generated checksum manifests; compare every extracted file.
        stem,files,sums,rec=archive_contents(archives,q)
        total+=rec["extracted_bytes"]
        if total>256*M:fail("total vendor proof budget")
        root=Path("vendor")/stem;c=root/".cargo-checksum.json"
        expected=v["crates"][stem]
        if root.is_symlink() or any(x.is_symlink() for x in root.rglob("*")):
            fail("vendor symlink")
        if any(expected.get(k)!=z for k,z in rec.items()):
            fail("vendor archive manifest")
        check(c,expected["checksum_file_sha256"])
        if json.loads(c.read_text())!=sums:
            fail("vendor checksum map vs authenticated archive")
        actual={str(x.relative_to(root)) for x in root.rglob("*") if x.is_file() and x!=c}
        if actual!=set(files):
            fail("vendor file set")
        for rel,data in files.items():
            if (root/rel).read_bytes()!=data:
                fail("vendor byte change "+stem+"/"+rel)

def compile_stage(tool_dir):
    m, p, pins = stage()
    evidence,expected_features,expected_tree=resolver_evidence(p)
    build_evidence,expected_artifacts=compile_evidence(expected_features,expected_tree)
    v2_evidence=prior_success(expected_features,expected_tree,build_evidence,expected_artifacts)
    verify_vendor(pins)
    no_competitors()
    initial = admission()
    fresh = ("Cargo.lock","target","cargo-home","tmp","home","lock.log","lock.stderr","metadata.json",
             "metadata.stderr","tree.log","tree.stderr","build.jsonl","build.stderr","symbols.txt","symbols.stderr","disassembly.txt","disassembly.stderr","build-receipt.json")
    if any(Path(n).exists() for n in fresh):
        fail("not fresh compile stage")
    tool = Path(tool_dir).resolve()
    cargo, rustc = tool/"cargo", tool/"rustc"
    for n in ("cargo-home","tmp","home"):
        Path(n).mkdir()
    env=private_env(tool)
    rv = subprocess.check_output([rustc,"-Vv"],env=env,text=True,timeout=5)
    cv = subprocess.check_output([cargo,"-Vv"],env=env,text=True,timeout=5)
    if ("commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf" not in rv
        or "host: x86_64-unknown-linux-gnu" not in rv
        or "commit-hash: 3acc79c0c841844675bc53a605922dbfc441e750" not in cv):
        fail("unexpected toolchain")
    minima, records = dict(initial), []
    receipt = {"status":"incomplete", "base":BASE,"pin_base":PIN_BASE,"product_sha256":PRODUCT,"fixture_sha256":FIXTURE,
               "v2_evidence_sha256":V2_EVIDENCE,"supervision_sha256":SUPERVISION,
               "pins_sha256":PINS,"resolver_evidence_sha256":EVIDENCE,"compile_evidence_sha256":COMPILE_EVIDENCE,
               "tree_only_artifact_features":build_evidence["tree_only_no_artifacts"],"materialization_sha256":sha("materialization.json"),
               "vendor_manifest_sha256":sha("vendor-manifest.json"),"rustc":rv,"cargo":cv,
               "initial_resources":initial,"resource_minima":minima,"records":records}
    signal.signal(signal.SIGTERM,interrupted)
    signal.signal(signal.SIGINT,interrupted)
    def execute(name,argv,out,err,seconds,cap):
        return supervise(name,argv,out,err,seconds,env,minima,records,cap)
    try:
        # Directory source contains only authentic d8-pinned archives. No
        # handmade final lock, no untouched app Cargo.lock update.
        execute("lock",[cargo,"generate-lockfile","--offline"],"lock.log","lock.stderr",90,2*M)
        lock = tomllib.loads(Path("Cargo.lock").read_text())["package"]
        lock_by = {q["name"]+"@"+q["version"]:q for q in lock}
        if len(lock_by) != len(lock) or ROOT not in lock_by:
            fail("lock root/identity")
        active = set(lock_by)-{ROOT}
        required = set(p["expected_artifact_features"]) | set(p["expected_metadata_only_features"])
        if not required <= active <= set(pins):
            fail("actual lock closure "+str(sorted(active)))
        for key in active:
            q = lock_by[key]
            if q.get("checksum") != pins[key]["sha256"] or q.get("source") != "registry+https://github.com/rust-lang/crates.io-index":
                fail("resolved non-pinned source "+key)
        # Fresh genuine offline resolution must reproduce the observed lock.
        check("Cargo.lock",evidence["expected_lock_sha256"])
        receipt["lock"] = {"sha256":sha("Cargo.lock"),"packages":sorted(active)}
        execute("metadata",[cargo,"metadata","--locked","--offline","--format-version","1","--filter-platform","x86_64-unknown-linux-gnu"],
                  "metadata.json","metadata.stderr",60,16*M)
        execute("tree",[cargo,"tree","--locked","--offline","--target","x86_64-unknown-linux-gnu","--edges","normal,build",
                        "--prefix","none","--no-dedupe","--format","{p}|{f}"],
                  "tree.log","tree.stderr",60,2*M)
        check("Cargo.lock",receipt["lock"]["sha256"])
        md,pkg,actual_features=metadata_features("metadata.json")
        if actual_features!=expected_features:
            receipt["unexpected_metadata"]=actual_features
            fail("metadata features differ; audit before build")
        tree=effective_tree_features("tree.log")
        if tree!=expected_tree:
            receipt["unexpected_tree"]=tree
            fail("effective Cargo tree features")
        receipt["metadata_features"]=actual_features
        receipt["tree_features"]=tree
        execute("release",[cargo,"build","--release","--locked","--offline","--jobs","1","-vv",
                             "--message-format=json-render-diagnostics"],"build.jsonl","build.stderr",360,32*M)
        check("Cargo.lock",receipt["lock"]["sha256"])
        artifacts, files, root_artifact = {}, {}, None
        for q in cargo_records("build.jsonl",pkg,expected_tree,build_evidence,True):
            if q.get("reason") != "compiler-artifact":
                continue
            key = pkg[q["package_id"]]
            if key not in expected_artifacts or sorted(q["features"]) != expected_artifacts[key] or q["fresh"]:
                fail("compiler artifact features/fresh mismatch "+key)
            artifacts.setdefault(key, []).append({"kind":q["target"]["kind"],"features":q["features"],
                                                   "profile":q["profile"]})
            for name in q["filenames"]:
                path = Path(name).resolve()
                rel = str(path.relative_to(HERE/"target"))
                files["target/"+rel] = {"sha256":sha(path),"bytes":path.stat().st_size}
            if key == ROOT and q.get("executable"):
                if root_artifact is not None:
                    fail("duplicate final artifact")
                root_artifact = q
        if (set(artifacts)!=set(expected_artifacts) or root_artifact is None
            or {k:sorted(e["kind"] for e in events) for k,events in artifacts.items()}
               !={**build_evidence["prior_compiler_artifact_kinds"],ROOT:[["bin"]]}):
            receipt["actual_compiler_artifacts"] = artifacts
            fail("compiler artifact package set")
        prof = root_artifact["profile"]
        if prof["opt_level"] != "s" or prof["debug_assertions"] or prof["overflow_checks"]:
            fail("fixture release profile")
        elf = Path(root_artifact["executable"]).resolve()
        if elf != HERE/"target/release/dispatch-hit-test-phase" or elf.read_bytes()[:4] != b"\x7fELF":
            fail("final ELF")
        # Diagnostic compiler output only, not execution of the fixture.
        execute("symbols",["/usr/bin/nm","-C","-S","--defined-only",str(elf)],"symbols.txt","symbols.stderr",30,2*M)
        execute("disassembly",["/usr/bin/objdump","-d","-C",str(elf)],"disassembly.txt","disassembly.stderr",30,8*M)
        if any(Path(n).stat().st_size!=0 for n in ("symbols.stderr","disassembly.stderr")):
            fail("compiler diagnostic stderr")
        if any(Path(n).stat().st_size==0 for n in ("symbols.txt","disassembly.txt")):
            fail("missing compiler diagnostics")
        # Repeat full stage and genuine archive proof after compiler exits.
        if stage()!=(m,p,pins):fail("source receipt changed")
        if resolver_evidence(p)!=(evidence,expected_features,expected_tree):fail("resolver evidence changed")
        if compile_evidence(expected_features,expected_tree)!=(build_evidence,expected_artifacts):fail("compile evidence changed")
        if prior_success(expected_features,expected_tree,build_evidence,expected_artifacts)!=v2_evidence:fail("successful predecessor evidence changed")
        verify_vendor(pins)
        check("materialization.json",receipt["materialization_sha256"])
        check("vendor-manifest.json",receipt["vendor_manifest_sha256"])
        check("Cargo.lock",receipt["lock"]["sha256"])
        for rel,e in files.items():
            check(rel,e["sha256"])
            if Path(rel).stat().st_size!=e["bytes"]:fail("artifact byte size changed")
        now=resources()
        if now["workspace"]<1024*M or now["tmp"]<512*M or now["mem"]<2048*M:fail("post-build resources")
        receipt.update(status="complete",artifact_features=artifacts,artifact_files=files,
                       elf={"path":str(elf.relative_to(HERE)),"sha256":sha(elf),"bytes":elf.stat().st_size})
    except BaseException as exc:
        receipt["status"] = "failed"
        receipt["error"] = repr(exc)
        raise
    finally:
        receipt["logs"] = {n:{"sha256":sha(n),"bytes":Path(n).stat().st_size}
                           for n in ("lock.log","lock.stderr","metadata.json","metadata.stderr","tree.log","tree.stderr","build.jsonl","build.stderr","symbols.txt","symbols.stderr","disassembly.txt","disassembly.stderr")
                           if Path(n).is_file()}
        save("build-receipt.json",receipt)
    print(json.dumps({"status":"link-only-done","elf":receipt["elf"],"receipt_sha256":sha("build-receipt.json")}))
if __name__ == "__main__":
    if len(sys.argv) != 3:
        fail("explicit vendor or compile grant required")
    if sys.argv[1] == "--explicit-archive-stage-grant":
        vendor(sys.argv[2])
    elif sys.argv[1] == "--explicit-compile-grant":
        compile_stage(sys.argv[2])
    else:
        fail("unknown mode")
