#!/usr/bin/env python3
"""Separate guarded System phase; never compile or use Cargo."""
import base64,csv,hashlib,json,os,shutil,signal,subprocess,sys,tempfile,time
if not __debug__:raise RuntimeError("assertion guards require normal Python")
from pathlib import Path
here=Path(__file__).resolve().parent;os.chdir(here)
assert here.name=="android-ime-edit-origin-v2-2bee-phase"
assert len(sys.argv)==5 and sys.argv[1]=="--explicit-system-only-measurement-grant"
cpu=int(sys.argv[2]);elfsha=sys.argv[3];dest=Path(sys.argv[4]).resolve()
assert cpu in os.sched_getaffinity(0) and not dest.exists() and dest.parent==here
assert not (set(subprocess.check_output(["ps","-eo","comm="],text=True).split()) & {"cargo","rustc","ld.lld","fixture-system"})
def sha(p,cap=8*1024*1024):
    p=Path(p);assert p.is_file() and p.stat().st_size<=cap,(str(p),cap)
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def check(p,h,n=None):
    p=Path(p);assert p.is_file()
    if n is not None:assert p.stat().st_size==n,(str(p),n)
    assert sha(p,n if n is not None else 8*1024*1024)==h,(str(p),h)
helper_sha="537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"
check("phase_supervision.py",helper_sha,5438)
# Import only checked source, no unverified module execution.
assert not (here/"__pycache__").exists()
sys.dont_write_bytecode=True
import phase_supervision as sup
assert Path(sup.__file__).resolve()==here/"phase_supervision.py"
receipt_sha=sha("build-receipt.json");runner_sha=sha(Path(__file__).resolve())
r=json.loads(Path("build-receipt.json").read_text())
assert r["status"]=="complete" and r["revision"]=="IME edit-origin V2 inline-always after exact #1347"
assert r["base"]=="2bee191c3fa581e07a4e601913272ae873f3b685" and r["exit"]==0 and r["stop"]is None
assert r["source"]=={"draft-old.rs":"23f238cd6b475e6144ba4f9d3489266c047a5daffbd062ed1a839598c358eda7","draft-new.rs":"6b70a0b4b969d38733e600eb9441309a3d733670f029f96331573425774485b5","fixture.rs":"1c981240e6762ee14d66f7d72033a209dd4bcc6fba5985006aff2b4032e8e2ba","phase_supervision.py":"537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"}
assert r["composed_patch_sha256"]=="09cbcdc04570476d797c60bea24945f4026683ecc6c3b83949993549e08b68ea"
assert r["dependency_1347_sha256"]=="142d3c7604f8f66c29bd856f45b387f3adeba6aa45089d10354a3321559320fb"
assert r["prior_toolchain_receipt_sha256"]=="aad485382b616f01b09e382a98fed3210f0ba1d6fe8f3b0d684dbb925f298f4b"
assert r["rustc_sha256"]=="4b5fa0c9e8728ad557ac46724cfeee63b8e5849dd3c3e93f9f21ff32967730df"
guard_sha="d24f50ea203157f5e2b5ff98c44c5a3e5feb52b7815836499e9e86e8c3e864b6"
assert r["guard_sha256"]==guard_sha
elf=Path(r["elf"]["path"]).resolve();assert elf==here/"fixture-system"
assert r["elf"]["sha256"]==elfsha
prior=here.parent/"android-older-footer-v1-1-2bee-phase"
rustc=here.parent/"toolchain-1.100.1/install/bin/rustc"
def verify_inputs():
    check("build-receipt.json",receipt_sha);check(Path(__file__).resolve(),runner_sha)
    check("guarded-build.py",guard_sha)
    for n,h in r["source"].items():check(n,h)
    for n,v in r["logs"].items():check(n,v["sha256"],v["bytes"])
    check(elf,elfsha,r["elf"]["bytes"])
    check(prior/"build-receipt.json",r["prior_toolchain_receipt_sha256"])
    pr=json.loads((prior/"build-receipt.json").read_text())
    assert pr["status"]=="complete" and pr["rustc"]==r["rustc"]
    assert pr["actual_final_rustc_link"]["argv"][0]==str(rustc)
    check(rustc,r["rustc_sha256"],647384)
    assert (here/"rustc-version.log").read_text()==r["rustc"]
verify_inputs()
M=1024*1024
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
    host=next(int(l.split()[1])*1024 for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
    cg=cgroup_memory()["headroom"]
    return {"workspace":shutil.disk_usage(here).free,"tmp":shutil.disk_usage("/tmp").free,
        "mem":min(host,cg)if cg is not None else host}
initial=resources();initial_cgroup=cgroup_memory()
assert initial["workspace"]>=2048*M and initial["tmp"]>=512*M and initial["mem"]>=3072*M,initial
minima=initial.copy();t0=time.monotonic()
def guard():
    now=resources()
    for k,v in now.items():minima[k]=min(minima[k],v)
    assert now["workspace"]>=1024*M and now["tmp"]>=256*M and now["mem"]>=1024*M,now
    assert time.monotonic()-t0<900,"own 900s suite deadline"
_interrupt=None;_critical=False
def interrupted(sig,frame):
    global _interrupt
    _interrupt=sig
    if not _critical:raise InterruptedError(f"outer signal {sig}")
signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
group_stats={"cleanups":0,"groups_signaled":0,"live_members_before_cleanup":0,"live_members_after_cleanup":0}
def invoke(*args):
    global _critical
    if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
    guard()
    argv=["taskset","-c",str(cpu),str(elf),*map(str,args)]
    start=time.monotonic();p=None;cleanup=None
    limit=sup.limit_child_files(sup.RUN_FILE_CAP)
    with tempfile.TemporaryFile(dir=dest)as a,tempfile.TemporaryFile(dir=dest)as b:
        try:
            try:
                _critical=True
                p=subprocess.Popen(argv,stdout=a,stderr=b,start_new_session=True,preexec_fn=limit)
                # Defer repeated external signals until this owned group is reaped.
                # Poll the pending flag while the leader remains unreaped.
                if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
                while not sup.leader_exited(p):
                    if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
                    guard()
                    assert time.monotonic()-start<25,"own invocation deadline"
                    assert os.fstat(a.fileno()).st_size+os.fstat(b.fileno()).st_size<=sup.RUN_LOG_CAP,"log budget"
                    time.sleep(.2)
            finally:
                _critical=True
                try:
                    if p is not None:cleanup=sup.cleanup_group(p)
                finally:
                    _critical=False
            if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
            assert cleanup is not None
            group_stats["cleanups"]+=1;group_stats["groups_signaled"]+=int(cleanup["signaled"])
            group_stats["live_members_before_cleanup"]+=len(cleanup["live_before"])
            group_stats["live_members_after_cleanup"]+=len(cleanup["live_after"])
            guard()
            assert not cleanup["inspection_errors"] and not cleanup["kill_errors"],cleanup
            assert not cleanup["live_after"],cleanup
            assert not cleanup["live_before"],("unexpected live descendants after leader exit",cleanup)
            assert os.fstat(a.fileno()).st_size+os.fstat(b.fileno()).st_size<=sup.RUN_LOG_CAP,"log budget"
            assert time.monotonic()-start<25,"own invocation deadline"
            a.seek(0);b.seek(0)
            out=a.read(sup.RUN_FILE_CAP);err=b.read(sup.RUN_FILE_CAP)
            assert p.returncode==0 and not err,(args,p.returncode,err)
            return out.decode()
        except BaseException as e:
            _critical=True
            try:
                with (dest/"failed-invocation.json").open("x")as log:
                    json.dump({"argv":argv,"rc":p.returncode if p else None,"failure":repr(e),"outer_signal":_interrupt,
                        "own_group_cleanup":cleanup,"kernel_file_cap":sup.RUN_FILE_CAP,
                        "stdout":sup.capture(a,sup.RUN_FILE_CAP),"stderr":sup.capture(b,sup.RUN_FILE_CAP),"resources":resources()},log,indent=2)
                    log.write("\n")
            finally:
                _critical=False
            raise


plan=[["short-commit",200000],["short-compose",200000],["short-selection",400000],["mixed16k-commit",15000],["mixed96k-commit",5000],["cjk96k-compose",5000],["mixed96k-compose",5000],["mixed96k-earlier-mark",5000],["mixed96k-far-selection",5000],["mixed96k-selection",5000],["ascii96k-tail",20000],["ascii96k-middle",10000],["cjk8191-commit",15000],["cjk8192-commit",15000]]
orders=[("A0","B","A1"),("B","A1","A0"),("A1","A0","B")]
assert len(plan)==14 and len({name for name,_ in plan})==14
dest.mkdir()
parity=invoke("parity");(dest/"parity.log").write_text(parity)
lines=parity.splitlines();assert len(lines)==15 and lines[-1]=="EDGES,30,exact"
oracle={}
for (name,_),line in zip(plan,lines):
    x=line.split(",");assert len(x)==7 and x[:2]==["PARITY",name],line
    origin,n,capacity,revision,checksum=map(int,x[2:])
    assert n>=origin and capacity>=n and revision>=0 and checksum>=0
    oracle[name]=(origin,n,capacity,revision,checksum)
assert len(oracle)==14
rows=0;zeros=0;invalid=0;short=0;overaccounted=0
CPU_FLOOR_NS=20_000_000
with (dest/"raw.csv").open("x",newline="")as f:
    w=csv.writer(f)
    w.writerow(["case","trial","position","label","variant","rounds","units","cpu_ns","wall_ns","checksum","text_bytes","capacity","origin_utf16","cpu_valid"])
    for name,rounds in plan:
        expected=None
        origin,n,capacity,_,_=oracle[name]
        for trial in range(9):
            for pos,label in enumerate(orders[trial%3]):
                variant="new"if label=="B"else"old"
                out=invoke("bench",name,variant,rounds).splitlines();assert len(out)==1,out
                x=out[0].split(",");assert len(x)==11 and x[:4]==["BENCH",name,variant,str(rounds)],x
                units,c,wall,h,size,cap,at=map(int,x[4:])
                assert units==2*rounds and c>=0 and wall>0 and h>=0
                assert (at,size,cap)==(origin,n,capacity),(name,at,size,cap,oracle[name])
                if expected is None:expected=h
                assert h==expected
                too_short=c<CPU_FLOOR_NS or wall<CPU_FLOOR_NS
                too_large=c>wall*1.10+1_000_000
                valid=not too_short and not too_large
                invalid+=int(not valid);short+=int(too_short);overaccounted+=int(too_large);zeros+=int(c==0)
                w.writerow([name,trial,pos,label,variant,rounds,units,c,wall,h,size,cap,at,int(valid)]);f.flush()
                rows+=1
assert rows==14*9*3==378
assert group_stats=={"cleanups":379,"groups_signaled":379,"live_members_before_cleanup":0,"live_members_after_cleanup":0}
guard();verify_inputs()
manifest={"status":"complete","mode":"primary","base":r["base"],"elf_sha256":elfsha,
    "build_receipt_sha256":receipt_sha,"runner_sha256":runner_sha,"guard_sha256":guard_sha,"helper_sha256":helper_sha,
    "rustc_sha256":r["rustc_sha256"],"source":r["source"],"composed_patch_sha256":r["composed_patch_sha256"],
    "dependency_1347_sha256":r["dependency_1347_sha256"],"cpu":cpu,"plan":plan,"orders":orders,"trials_per_case":9,
    "rows":rows,"parity_lines":len(lines),"zero_cpu_rows":zeros,"invalid_cpu_rows":invalid,"short_cpu_rows":short,"overaccounted_cpu_rows":overaccounted,
    "cpu_valid_rule":"whole sample CPU and wall >=20ms and CPU <=1.10*wall+1ms; all3 valid for paired CPU, otherwise invalid even if nonzero; all wall retained",
    "unit":"one actual proxy packet, 2 per pair; warm first pair outside timed",
    "kernel_file_cap":sup.RUN_FILE_CAP,"polled_aggregate_log_cap":sup.RUN_LOG_CAP,"own_group_cleanup":group_stats,
    "parity_sha256":sha(dest/"parity.log"),"raw_sha256":sha(dest/"raw.csv"),"initial_resources":initial,
    "resource_minima":minima,"initial_cgroup_memory":initial_cgroup,"final_cgroup_memory":cgroup_memory(),"elapsed_s":time.monotonic()-t0,
    "scope":"Exact std-only Draft proxy source subset, composed #1347 baseline vs V1; no UnicodeSegmentation substitution, no native/Java/device/render/full-app/PSS claim. Actual System allocator; no memory observer. Strict ordinary and fallback controls; no automatic retry or acceptance."}
(dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n");print(json.dumps(manifest))
