#!/usr/bin/env python3
"""Exact no-Cargo skill-pack final sort/membership phase. Explicit serial grants."""
import pathlib,sys,json,hashlib,subprocess,os,re,time,signal,tempfile,base64,math,stat
P=pathlib.Path
Path=P
assert len(sys.argv)==7,"MODE REPO STAGE RUSTC CPU GRANT"
mode,repo,stage,rustc,cpu,grant=sys.argv[1:]

repo,stage,rustc=map(lambda p:P(p).resolve(),(repo,stage,rustc));cpu=int(cpu)
assert mode in ("build-system","build-counting","bench","bench-repeat")
assert grant==("exclusive-compiler-grant"if mode.startswith("build-")else"exclusive-benchmark-grant")
assert stage.name=="modules-skill-pack-disabled-membership-v1-2-phase-20270101" and repo.name=="repo" and repo.parent.name=="modules-owned-metadata-v2-phase-20270101" and stage.parent==repo.parent.parent
assert not stage.is_relative_to(repo)and cpu in os.sched_getaffinity(0)
assets=stage/"assets";out=stage/"out";manifest=assets/"manifest.json";fixture=assets/"fixture.rs";patch=assets/"candidate.patch"
MSHA="b94144933293fc0f761d5068475250abf1a750ca76c3e06dd6948c60c441f572"
def sha(p):
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def idb(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def frozen_read(p):
    # Snapshot exact regular-file bytes and identity; no symlink or path swap.
    def st(x):return {"dev":x.st_dev,"ino":x.st_ino,"bytes":x.st_size,"mtime_ns":x.st_mtime_ns,"ctime_ns":x.st_ctime_ns}
    before=p.lstat();assert stat.S_ISREG(before.st_mode)
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),"rb")as f:
        first=os.fstat(f.fileno());assert stat.S_ISREG(first.st_mode)and st(first)==st(before)
        b=f.read();assert len(b)==first.st_size and st(os.fstat(f.fileno()))==st(first)
    assert st(p.lstat())==st(first)
    return b,{**st(first),"sha256":hashlib.sha256(b).hexdigest()}
def frozen(p):return frozen_read(p)[1]
def write(p,x):
    with p.open("x")as f:json.dump(x,f,indent=2,sort_keys=True);f.write("\n")
guard_path=P(__file__).resolve();assert guard_path==assets/"phase-guard.py"
manifest_bytes,manifest_entry=frozen_read(manifest);assert manifest_entry["sha256"]==MSHA
M=json.loads(manifest_bytes);guard_entry=frozen(guard_path);GSHA=guard_entry["sha256"]
helper_expected={"phase_supervision.py":(5438,"537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"),"own_child.py":(2214,"2dad335c1de91264a1ccb1b6c6c5deb548490df96f2279185f4de3b0d479dba3")}
helpers={name:frozen(assets/name)for name in helper_expected}
for name,(n,h)in helper_expected.items():assert helpers[name]["bytes"]==n and helpers[name]["sha256"]==h
import phase_supervision as sup
import own_child as ownership
assert P(sup.__file__).resolve()==assets/"phase_supervision.py" and P(ownership.__file__).resolve()==assets/"own_child.py"
def git(*a):return subprocess.check_output(["git","-C",str(repo),*a],text=True).strip()
def apply_model(text,files):
    out=files.copy()
    for chunk in re.split(r"(?=^--- a/)",text.decode(),flags=re.M):
        if not chunk.startswith("--- a/"):continue
        ls=chunk.splitlines(keepends=True);path=ls[0][6:].rstrip("\n");assert path in out and ls[1]=="+++ b/"+path+"\n"
        old=out[path].decode().splitlines(keepends=True);new=[];cur=0;j=2
        while j<len(ls):
            line=ls[j];j+=1
            if not line.startswith("@@ "):continue
            h=re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@",line);assert h
            st=int(h[1])-1;nl=int(h[2]or 1);nr=int(h[4]or 1);left=[];right=[]
            while nl or nr:
                l=ls[j];j+=1;c=l[0];assert c in " +-"
                if c in " -":left.append(l[1:]);nl-=1
                if c in " +":right.append(l[1:]);nr-=1
                assert nl>=0 and nr>=0
            assert old[st:st+len(left)]==left and st>=cur,(path,st)
            new.extend(old[cur:st]);new.extend(right);cur=st+len(left)
        new.extend(old[cur:]);out[path]="".join(new).encode()
    return out
def verify_source():
    assert git("rev-parse","HEAD")==M["base"]and git("rev-parse","HEAD^{tree}")==M["tree"]and not git("status","--porcelain")
    assert sha(repo/"Cargo.lock")==M["lock_sha256"]and sha(repo/"Cargo.toml")==M["manifest_sha256"]
    for p,b in M["source_lock_blobs"].items():assert idb((repo/p).read_bytes())["git_blob"]==b
    core=repo.parent/"cargo-home/git/checkouts/proteus-core-7355afd4bdf4a66a/6b35ec5"
    assert subprocess.check_output(["git","-C",str(core),"rev-parse","HEAD"],text=True).strip()==M["core_pin"]
    subprocess.run(["git","-C",str(core),"diff","--exit-code","HEAD"],check=True)
    src={}
    for path,r in M["source"].items():
        b=(repo/path).read_bytes();assert idb(b)==r["pre"];src[path]=b
    p=patch.read_bytes();f=fixture.read_bytes();assert idb(p)=={k:M["patch"][k]for k in("bytes","sha256","git_blob")}and idb(f)==M["fixture"]
    after=apply_model(p,src);assert all(idb(after[k])==v["post"]for k,v in M["source"].items())
    subprocess.run(["git","-C",str(repo),"apply","--check","--whitespace=error-all",str(patch)],check=True)
    path="tool/skill-pack/src/discovery.rs"
    starts={"types":b"#[derive(Clone, Copy, Debug, Eq, PartialEq)]\npub(crate) enum SkillSource","oldBlock":b"    for skill in &mut skills {\n        skill.enabled &= !settings.disabled.contains(&skill.id);","newHelper":b"// The complete catalog already needs stable identity order."}
    for name,marker in starts.items():
        r=M["slices"][name];source=after[path]if name=="newHelper"else src[path];i=source.index(marker);part=source[i:i+r["bytes"]]
        assert idb(part)==r and f.count(part)==1,name
def available(p):
    while not p.exists():p=p.parent
    x=os.statvfs(p);return x.f_bavail*x.f_frsize
def cgroup_memory():
    # Finite current/ancestor cgroup limits can be tighter than MemAvailable.
    # Some isolated executors hide this mount; record unobservable, never
    # claim an unlimited cgroup because it cannot be read.
    root=Path("/sys/fs/cgroup")
    try:
        group=next(l.split(":",2)[2]for l in Path("/proc/self/cgroup").read_text().splitlines()if l.startswith("0::"))
        directory=(root/group.lstrip("/")).resolve()
        if not root.is_dir() or not directory.is_relative_to(root.resolve()):
            return {"status":"unobservable","headroom":None}
        values=[];observed=0;missing=0
        while directory.is_relative_to(root.resolve()):
            try:
                maximum=(directory/"memory.max").read_text().strip()
                current=int((directory/"memory.current").read_text().strip());observed+=1
                if maximum!="max":values.append(max(0,int(maximum)-current))
            except(OSError,ValueError):missing+=1
            if directory==root.resolve():break
            directory=directory.parent
        status="finite"if values else"observed-unlimited"if observed and not missing else"unobservable"
        return {"status":status,"headroom":min(values)if values else None,"levels":observed,"missing_levels":missing}
    except (OSError,StopIteration,ValueError):
        return {"status":"unobservable","headroom":None}
def resources():
    host=next(int(l.split()[1])*1024 for l in P("/proc/meminfo").read_text().splitlines()if l.startswith("MemAvailable:"))
    cg=cgroup_memory()["headroom"]
    return {"workspace":min(available(stage),available(repo)),"tmp":available(P("/tmp")),"mem":min(host,cg)if cg is not None else host}
def safe(r,k):return all(r[n]>=v*1048576 for n,v in M[k].items())
assert safe(resources(),"entry");verify_source()
assert sha(rustc)==M["rustc_sha256"]
rv=subprocess.check_output([str(rustc),"-vV"],text=True);assert rv.startswith("rustc 1.100.1 ")and "commit-hash: "+M["rustc_commit"]in rv and "host: x86_64-unknown-linux-gnu"in rv
for n in subprocess.check_output(["ps","-eo","comm="],text=True).splitlines():assert n.strip()not in("cargo","rustc","cc1","cc1plus","clang","ld.lld","rust-lld","zig","gcc","ld"),n
ownership.install()
deadline=time.monotonic()+(600 if mode.startswith("build-")else 3600)
class GuardStop(RuntimeError):pass
def run(argv,env,timeout,cap,cwd):
    ownership.pending()
    assert time.monotonic()<deadline and safe(resources(),"stop")
    before=resources();cgroup_before=cgroup_memory();low=before.copy();t=time.monotonic();start_ns=time.time_ns();failure=None
    # Exact reviewed Android supervisor: bounded per-file kernel limits and
    # owned unreaped process-group identity through every failure/signal.
    file_cap=sup.BUILD_FILE_CAP if mode.startswith("build-")else sup.RUN_FILE_CAP
    limit=sup.limit_child_files(file_cap)
    with tempfile.TemporaryFile(dir=out)as a,tempfile.TemporaryFile(dir=out)as b:
        child=None;cleanup={}
        try:
            with ownership.owned(argv,cleanup=cleanup,cwd=cwd,env=env,stdout=a,stderr=b,preexec_fn=limit)as (child,cleanup):
                while True:
                    ownership.pending()
                    r=resources();low={k:min(low[k],r[k])for k in low}
                    if not safe(r,"stop"):raise GuardStop("resource")
                    if time.monotonic()>deadline or time.monotonic()-t>timeout:raise GuardStop("timeout")
                    if os.fstat(a.fileno()).st_size+os.fstat(b.fileno()).st_size>cap:raise GuardStop("log_budget")
                    if sup.leader_exited(child):break
                    time.sleep(.2)
        except GuardStop as e:failure=str(e)
        except BaseException as e:failure="supervision: "+repr(e)[:4096]
        after=resources();cgroup_after=cgroup_memory();low={k:min(low[k],after[k])for k in low}
        aa=sup.capture(a,cap);bb=sup.capture(b,cap);sizes=[aa["bytes"],bb["bytes"]]
        if not failure and (not safe(after,"stop")or sum(sizes)>cap or time.monotonic()>deadline or time.monotonic()-t>timeout):failure="post_limit"
        if not failure and (not cleanup or cleanup["live_before"] or cleanup["live_after"]or cleanup["inspection_errors"]or cleanup["kill_errors"]):failure="group_cleanup"
        stdout=base64.b64decode(aa["prefix_b64"]);stderr=base64.b64decode(bb["prefix_b64"])
    row={"argv":argv,"rc":None if child is None else child.returncode,"failure":failure,"start_ns":start_ns,"elapsed_ns":int((time.monotonic()-t)*1e9),
      "stdout_bytes":sizes[0],"stderr_bytes":sizes[1],"stdout_sha256":aa["sha256"],"stderr_sha256":bb["sha256"],"stdout_b64":aa["prefix_b64"],"stderr_b64":bb["prefix_b64"],
      "truncated":aa["oversized"]or bb["oversized"],"resources_before":before,"resources_after":after,"minimum_sampled":low,
      "cgroup_before":cgroup_before,"cgroup_after":cgroup_after,"cleanup":cleanup,"kernel_per_file_cap":file_cap,"combined_log_cap":cap,
      "oversized_capture":{k:v for k,v in (("stdout",aa),("stderr",bb))if v["oversized"]}}
    return row,stdout
def trust_inputs():
    assert frozen(manifest)==manifest_entry and frozen(guard_path)==guard_entry and sha(rustc)==M["rustc_sha256"]
    assert {name:frozen(assets/name)for name in helpers}==helpers
def post():
    trust_inputs();verify_source();trust_inputs();assert safe(resources(),"after")
def build_argv(kind,d,build_cpu):
    assert kind in ("system","counting") and str(build_cpu).isdigit()
    argv=["taskset","-c",str(build_cpu),str(rustc),"--edition=2024","--crate-name","skill_disabled_phase","-O","--check-cfg=cfg(counted)","-C","link-arg=-fuse-ld=lld",str(fixture),"-o",str(d/"fixture")]
    if kind=="counting":argv+=["--cfg","counted"]
    return argv
def linked(kind):
    d=out/kind;e=d/"fixture"
    cb,ci=frozen_read(d/"complete.json");bb,bi=frozen_read(d/"build.json");eb,ei=frozen_read(e)
    c=json.loads(cb);b=json.loads(bb)
    assert c["manifest_sha"]==MSHA and c["guard_sha"]==GSHA and c["kind"]==kind and c["candidate_sha"]==M["patch"]["sha256"]and c["fixture_sha"]==M["fixture"]["sha256"]and c["rustc_sha256"]==M["rustc_sha256"]
    assert ei["bytes"]==c["bytes"] and ei["sha256"]==c["elf_sha"]and eb[:4]==b"\x7fELF"and os.access(e,os.X_OK)and bi["sha256"]==c["build_sha"]
    assert b["rc"]==0 and b["failure"]is None and not b["truncated"]and ei["mtime_ns"]>=b["start_ns"]
    assert b["cleanup"]["leader_rc"]==0 and all(not b["cleanup"][k]for k in ("live_before","live_after","inspection_errors","kill_errors"))
    assert b["argv"]==build_argv(kind,d,b["argv"][2])
    assert c["manifest_entry"]==manifest_entry and c["guard_entry"]==guard_entry and c["helper_entry"]==helpers
    assert c["build_entry"]==bi and c["elf_entry"]==ei
    assert set(c["linked_entry"])==({"system"}if kind=="counting"else set())
    return {"receipt":ci,"build":bi,"elf":ei,"linked_entry":c["linked_entry"]}
if mode.startswith("build-"):
    kind=mode.removeprefix("build-")
    prior={}
    if kind=="system":assert not out.exists();out.mkdir(exist_ok=False)
    else:prior["system"]=linked("system")
    d=out/kind;d.mkdir(exist_ok=False);(d/"tmp").mkdir()
    env=dict(os.environ)
    for k in list(env):
        if k.startswith("CARGO_")or k in("RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","RUSTC_BOOTSTRAP","RUSTDOCFLAGS","RUSTDOC","RUSTC","RUSTUP_TOOLCHAIN"):env.pop(k,None)
    env.update(LC_ALL="C",LANG="C",TMPDIR=str(d/"tmp"))
    e=d/"fixture";assert not e.exists()
    argv=build_argv(kind,d,cpu)
    row,stdout=run(argv,env,240,1048576,d);write(d/"build.json",row)
    assert row["rc"]==0 and row["failure"]is None and not row["truncated"] and e.is_file()and os.access(e,os.X_OK)and e.stat().st_mtime_ns>=row["start_ns"]and e.read_bytes()[:4]==b"\x7fELF"
    bentry=frozen(d/"build.json");eentry=frozen(e)
    post()
    assert frozen(d/"build.json")==bentry and frozen(e)==eentry
    for k,snapshot in prior.items():assert linked(k)==snapshot
    h=eentry["sha256"]
    write(d/"complete.json",{"kind":kind,"manifest_sha":MSHA,"guard_sha":GSHA,"candidate_sha":M["patch"]["sha256"],"fixture_sha":M["fixture"]["sha256"],"bytes":eentry["bytes"],"elf_sha":h,"build_sha":bentry["sha256"],"rustc_sha256":M["rustc_sha256"],"manifest_entry":manifest_entry,"guard_entry":guard_entry,"helper_entry":helpers,"build_entry":bentry,"elf_entry":eentry,"linked_entry":prior})
    assert linked(kind)["elf"]==eentry
    print("LINK_DONE",kind,h);sys.exit(0)
snapshots={kind:linked(kind)for kind in("system","counting")}
assert snapshots["counting"]["linked_entry"]=={"system":snapshots["system"]}
elfs={kind:out/kind/"fixture"for kind in snapshots}
d=out/mode;d.mkdir(exist_ok=False)
for p in("home","proteus-home","tmp","xdg-config","xdg-cache","xdg-data","xdg-state","xdg-runtime"):(d/p).mkdir(mode=0o700)
env={"PATH":os.environ["PATH"],"HOME":str(d/"home"),"PROTEUS_HOME":str(d/"proteus-home"),"TMPDIR":str(d/"tmp"),"LANG":"C","LC_ALL":"C","XDG_CONFIG_HOME":str(d/"xdg-config"),"XDG_CACHE_HOME":str(d/"xdg-cache"),"XDG_DATA_HOME":str(d/"xdg-data"),"XDG_STATE_HOME":str(d/"xdg-state"),"XDG_RUNTIME_DIR":str(d/"xdg-runtime")}
raw=(d/"raw.jsonl").open("x");records=0
def call(kind,args):
    global records
    trust_inputs();assert linked(kind)==snapshots[kind]
    row,stdout=run(["taskset","-c",str(cpu),str(elfs[kind]),*args],env,240,1048576,d)
    row["kind"]=kind;row["command"]=args;raw.write(json.dumps(row,separators=(",",":"))+"\n");raw.flush();records+=1
    assert row["rc"]==0 and row["failure"]is None and not row["truncated"]and row["stderr_bytes"]==0,args
    assert linked(kind)==snapshots[kind]
    return stdout.decode().splitlines()
parity={}
for kind in elfs:
    lines=call(kind,["parity","all"]);assert len(lines)==len(M["cases"])
    result={}
    for line in lines:
        a=line.split();n=a[1]
        assert len(a)==7 and a[0]=="parity"and n in M["cases"]and n not in result
        p,q,en,old,new=[int(x.split("=")[1])for x in a[2:]];assert 0<=en<=p<=128 and q>=0 and old>=0 and new>=0
        if p<=8 or q<=8:assert old==new
        if n in ("nine-nine-all-hit","nine-nine-all-hit-duplicates"):assert (p,q,en)==(9,9,0)
        if n=="nine-nine-mixed-duplicates":assert (p,q,en)==(9,9,4)
        if n=="catalog128-10000-stale":assert (p,q,en,old)==(128,10000,128,1280000)and new<=90000
        result[n]=line
    assert set(result)==set(M["cases"]);parity[kind]=result
assert parity["system"]==parity["counting"]
expected=[("A1","A2","B"),("A2","B","A1"),("B","A1","A2")]
timing=[];counts=[]
for n,reps in M["cases"].items():
    lines=call("system",["time",n]);assert len(lines)==28 and lines[0]==parity["system"][n]
    for i,l in enumerate(lines[1:]):
        t,pos=divmod(i,3);a=l.split();assert a[:4]==["time",n,str(t),expected[t%3][pos]]and a[4]==f"repeats={reps}"and len(a)==7
        cpu_ns=float(a[5].split("=")[1]);wall_ns=float(a[6].split("=")[1]);assert math.isfinite(cpu_ns)and cpu_ns>0 and math.isfinite(wall_ns)and wall_ns>0
        timing.append({"case":n,"trial":t,"position":pos,"label":a[3],"repeats":reps,"cpu_ns":cpu_ns,"wall_ns":wall_ns})
    for arm in("A","B"):
        rows=call("counting",["count",n,arm]);assert len(rows)==1
        m=re.fullmatch(r"count (\S+) variant=([AB]) baseline=(\d+) retained=(\[[^\]]+\]) after_drop=(\[[^\]]+\])",rows[0])
        assert m and m[1]==n and m[2]==arm;base=int(m[3]);a,b=json.loads(m[4]),json.loads(m[5])
        for vals in(a,b):assert len(vals)==5 and all(type(x)is int and x>=0 for x in vals)and vals[3]==base+vals[1]-vals[2]and vals[4]>=max(base,vals[3])
        assert b[:2]==a[:2]and b[4]==a[4]and b[3]<=a[3]
        counts.append({"case":n,"arm":arm,"baseline":base,"retained":a,"after_drop":b})
    print("CASE_DONE",n,flush=True)
raw.close();assert records==M["phase_records"]==95 and len(timing)==M["timing_rows"]==837 and len(counts)==62
post()
for kind,snapshot in snapshots.items():assert linked(kind)==snapshot
write(d/"timing.json",timing);write(d/"counts.json",counts)
write(d/"complete.json",{"manifest_sha":MSHA,"guard_sha":GSHA,"candidate_sha":M["patch"]["sha256"],"fixture_sha":M["fixture"]["sha256"],"records":records,"raw_sha":sha(d/"raw.jsonl"),"timing_sha":sha(d/"timing.json"),"counts_sha":sha(d/"counts.json"),"elf_sha":{k:v["elf"]["sha256"]for k,v in snapshots.items()},"manifest_entry":manifest_entry,"guard_entry":guard_entry,"helper_entry":helpers,"linked_entry":snapshots,"linked_exit":{k:linked(k)for k in snapshots}})
print("BENCH_DONE",records,sha(d/"complete.json"))
