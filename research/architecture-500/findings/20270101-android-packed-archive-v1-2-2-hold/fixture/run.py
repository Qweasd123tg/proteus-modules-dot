#!/usr/bin/env python3
"""Separate guarded System phase; never compile or use Cargo."""
import base64,csv,hashlib,json,os,shutil,signal,subprocess,sys,tempfile,time
from pathlib import Path
here=Path(__file__).resolve().parent;os.chdir(here)
assert here.name=="android-packed-archive-v1-2-2-2bee-phase"
primary_mode=sys.argv[1:2]==["--explicit-system-only-measurement-grant"]
repeat_mode=sys.argv[1:2]==["--explicit-system-only-repeat-grant"]
assert (primary_mode and len(sys.argv)==5)or(repeat_mode and len(sys.argv)==6)
cpu=int(sys.argv[2]);elfsha=sys.argv[3];dest=Path(sys.argv[4]).resolve()
primary_dir=Path(sys.argv[5]).resolve()if repeat_mode else None
assert cpu in os.sched_getaffinity(0) and not dest.exists()
assert dest.parent==here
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
assert r["status"]=="complete" and r["revision"]=="V1.2.2 fixture-only independent page owner parity correction"
assert r["base"]=="2bee191c3fa581e07a4e601913272ae873f3b685" and r["exit"]==0 and r["stop"] is None
assert r["source"]["packed_archive.rs"]=="5bdc4e335f88a71b7ffdfd58e490c096fe8c6221255e36e258b4403fc9352b15"
assert r["source"]["fixture.rs"]=="57d8663d591677e5a9333aba350bdb74b4f14b25db8f37db07d1517987a0948b"
assert r["source"]["old_phase.rs"]=="cc2c2db62b63933ccbd13f2128b493698a0e7d404532c693b768ed53b4d2753f"
assert r["source"]["phase_supervision.py"]==helper_sha
assert r["prior_build_receipt_sha256"]=="aad485382b616f01b09e382a98fed3210f0ba1d6fe8f3b0d684dbb925f298f4b"
guard_sha="177d09e06f3f61b786406b08f9e711d07a2b02c5d7930a30d86ecb0e6245fbf7"
assert r["guard_sha256"]==guard_sha
elf=Path(r["elf"]["path"]).resolve();assert elf==here/"fixture-system"
assert r["elf"]["sha256"]==elfsha
prior=here.parent/"android-older-footer-v1-1-2bee-phase"
def verify_inputs():
    check("build-receipt.json",receipt_sha);check(Path(__file__).resolve(),runner_sha)
    check("guarded-build.py",guard_sha)
    for n,h in r["source"].items():check(n,h)
    for n,v in r["logs"].items():check(n,v["sha256"],v["bytes"])
    check(elf,elfsha,r["elf"]["bytes"])
    check(prior/"build-receipt.json",r["prior_build_receipt_sha256"])
    prior_r=json.loads((prior/"build-receipt.json").read_text())
    assert prior_r["status"]=="complete" and prior_r["artifact_files"]==r["prior_artifacts"]
    for n,v in r["prior_artifacts"].items():check(prior/n,v["sha256"],v["bytes"])
    for n,h in prior_r["source"].items():check(prior/n,h)
    for n,v in prior_r["logs"].items():check(prior/n,v["sha256"],v["bytes"])
    check(prior/"Cargo.lock",prior_r["generated_lock"]["sha256"],prior_r["generated_lock"]["bytes"])
    check(prior/"vendor-manifest.json",prior_r["vendor_manifest_sha256"])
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
                _critical=False
                if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
                while not sup.leader_exited(p):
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
shapes=[("plain",0),("plain",1),("plain",100),("plain",5000),("plain",50000),
    ("tool",15),("tool",16),("tool",99),("tool",100),("tool",5000),("tool",50000),("mixed",5000),("full",5000),("unicode",100)]
primary_plan=[
  [
    "plain",
    0,
    "flat",
    2000000
  ],
  [
    "plain",
    100,
    "flat",
    20000
  ],
  [
    "plain",
    0,
    "append",
    50000
  ],
  [
    "plain",
    1,
    "append",
    30000
  ],
  [
    "plain",
    1,
    "prepend",
    30000
  ],
  [
    "plain",
    100,
    "append",
    512
  ],
  [
    "plain",
    100,
    "prepend",
    512
  ],
  [
    "plain",
    100,
    "iterate",
    20000
  ],
  [
    "plain",
    100,
    "range",
    20000
  ],
  [
    "plain",
    100,
    "rewind",
    512
  ],
  [
    "tool",
    15,
    "append",
    3000
  ],
  [
    "tool",
    100,
    "append",
    512
  ],
  [
    "tool",
    100,
    "iterate",
    20000
  ],
  [
    "tool",
    100,
    "range",
    20000
  ],
  [
    "tool",
    15,
    "prepend-page",
    1000
  ],
  [
    "tool",
    16,
    "prepend-page",
    1000
  ],
  [
    "tool",
    99,
    "prepend-page",
    800
  ],
  [
    "tool",
    100,
    "prepend-page",
    800
  ],
  [
    "plain",
    5000,
    "append",
    20
  ],
  [
    "plain",
    5000,
    "prepend",
    20
  ],
  [
    "plain",
    5000,
    "iterate",
    300
  ],
  [
    "plain",
    5000,
    "range",
    30000
  ],
  [
    "plain",
    5000,
    "rewind",
    20
  ],
  [
    "plain",
    50000,
    "append",
    3
  ],
  [
    "plain",
    50000,
    "prepend",
    3
  ],
  [
    "plain",
    50000,
    "iterate",
    30
  ],
  [
    "plain",
    50000,
    "range",
    30000
  ],
  [
    "plain",
    50000,
    "rewind",
    3
  ],
  [
    "tool",
    50000,
    "append",
    3
  ],
  [
    "tool",
    50000,
    "prepend",
    3
  ],
  [
    "tool",
    50000,
    "iterate",
    30
  ],
  [
    "tool",
    50000,
    "range",
    30000
  ],
  [
    "tool",
    50000,
    "rewind",
    3
  ],
  [
    "mixed",
    5000,
    "iterate",
    300
  ],
  [
    "mixed",
    5000,
    "range",
    30000
  ],
  [
    "full",
    5000,
    "append",
    16
  ],
  [
    "full",
    5000,
    "range",
    30000
  ],
  [
    "full",
    5000,
    "rewind",
    16
  ],
  [
    "unicode",
    100,
    "append",
    256
  ],
  [
    "unicode",
    100,
    "range",
    20000
  ]
]
repeat_plan=[
  [
    "plain",
    0,
    "flat",
    8000000
  ],
  [
    "plain",
    100,
    "flat",
    80000
  ],
  [
    "plain",
    0,
    "append",
    200000
  ],
  [
    "plain",
    1,
    "append",
    120000
  ],
  [
    "plain",
    1,
    "prepend",
    120000
  ],
  [
    "plain",
    100,
    "append",
    2000
  ],
  [
    "plain",
    100,
    "prepend",
    2000
  ],
  [
    "plain",
    100,
    "iterate",
    80000
  ],
  [
    "plain",
    100,
    "range",
    80000
  ],
  [
    "plain",
    100,
    "rewind",
    2000
  ],
  [
    "tool",
    15,
    "append",
    12000
  ],
  [
    "tool",
    100,
    "append",
    2000
  ],
  [
    "tool",
    100,
    "iterate",
    80000
  ],
  [
    "tool",
    100,
    "range",
    80000
  ],
  [
    "tool",
    15,
    "prepend-page",
    1739
  ],
  [
    "tool",
    16,
    "prepend-page",
    1724
  ],
  [
    "tool",
    99,
    "prepend-page",
    1005
  ],
  [
    "tool",
    100,
    "prepend-page",
    1000
  ],
  [
    "plain",
    5000,
    "iterate",
    1200
  ],
  [
    "plain",
    5000,
    "range",
    120000
  ],
  [
    "plain",
    50000,
    "iterate",
    120
  ],
  [
    "plain",
    50000,
    "range",
    120000
  ],
  [
    "tool",
    50000,
    "iterate",
    120
  ],
  [
    "tool",
    50000,
    "range",
    120000
  ],
  [
    "mixed",
    5000,
    "iterate",
    1200
  ],
  [
    "mixed",
    5000,
    "range",
    120000
  ],
  [
    "full",
    5000,
    "range",
    120000
  ],
  [
    "unicode",
    100,
    "append",
    1024
  ],
  [
    "unicode",
    100,
    "range",
    80000
  ]
]
plan=primary_plan if primary_mode else repeat_plan
primary_receipt=None
def verify_primary():
    assert repeat_mode and primary_dir is not None and primary_dir.parent==here and primary_dir!=dest
    p=json.loads((primary_dir/"manifest.json").read_text())
    assert p["status"]=="complete" and p["mode"]=="primary" and p["plan"]==primary_plan
    assert p["elf_sha256"]==elfsha and p["build_receipt_sha256"]==receipt_sha and p["runner_sha256"]==runner_sha
    check(primary_dir/"raw.csv",p["raw_sha256"]);check(primary_dir/"parity.log",p["parity_sha256"])
    check(primary_dir/"logical-capacity.csv",p["logical_capacity_sha256"])
    return sha(primary_dir/"manifest.json")
if repeat_mode:primary_receipt=verify_primary()
orders=[("A0","B","A1"),("B","A1","A0"),("A1","A0","B")]
def keep(n):return 0 if n<=1 else min(n//8+3,n-1)
dest.mkdir()
parity=invoke("parity");lines=parity.splitlines()
assert len(lines)==34 and lines[0].startswith("LAYOUT,")
layout=list(map(int,lines[0].split(",")[1:]));assert len(layout)==6 and layout[0]==472
assert lines[-1]=="MUTATION,both-ends,rewind,clear,exact"
parity_by={}
i=1
for shape,n in shapes:
    for direction in ("append","prepend"):
        f=lines[i].split(",");i+=1
        assert f[:4]==["PARITY",shape,str(n),direction] and len(f)==6
        parity_by[(shape,n,direction)]=tuple(map(int,f[4:]))
    assert parity_by[(shape,n,"append")]==parity_by[(shape,n,"prepend")]
page_parity={}
for n in (15,16,99,100):
    f=lines[i].split(",");i+=1
    assert len(f)==5 and f[:3]==["PAGE_PARITY","tool",str(n)]
    page_parity[n]=tuple(map(int,f[3:]))
assert i==len(lines)-1
(dest/"parity.log").write_text(parity)

# Logical allocation owners/capacities, not malloc calls, process RSS/PSS,
# actual physical allocation size, or a device memory measurement.
memory_rows=0
with (dest/"logical-capacity.csv").open("x",newline="") as f:
    w=csv.writer(f)
    w.writerow(["shape","input_rows","variant","direction","stage","rows","owner_inline","row_slots","row_bytes",
        "block_slots","block_bytes","column_slots","column_bytes","leaf_bytes","backing_owners","leaf_owners",
        "original_logical_policy_bytes","requested_backing_and_leaf_bytes"])
    for shape,n in shapes:
        for direction in ("append","prepend"):
            both={}
            for variant in ("old","new"):
                out=invoke("memory",shape,n,variant,direction).splitlines()
                assert len(out)==3;both[variant]={}
                for stage,line,count in zip(("active","rewind","clear"),out,(n,keep(n),0)):
                    x=line.split(",")
                    assert len(x)==19 and x[:6]==["METRIC",shape,str(n),variant,direction,stage]
                    vals=list(map(int,x[6:]));assert len(vals)==13 and min(vals)>=0 and vals[0]==count
                    rows,inline,row_slots,row_bytes,block_slots,block_bytes,column_slots,column_bytes,leaf,backing,owners,policy,requested=vals
                    assert row_slots>=rows and policy==rows*layout[0]+leaf
                    assert requested==row_bytes+block_bytes+column_bytes+leaf
                    if variant=="old":assert not any((block_slots,block_bytes,column_slots,column_bytes)) and row_bytes==row_slots*layout[0]
                    else:assert row_bytes==row_slots*layout[3] and block_bytes==block_slots*layout[4]
                    if stage=="active":assert leaf==parity_by[(shape,n,direction)][1]
                    if stage=="clear":assert not any((rows,row_slots,row_bytes,block_slots,block_bytes,column_slots,column_bytes,leaf,backing,owners,policy,requested))
                    both[variant][stage]=(leaf,owners,policy)
                    w.writerow(x[1:]);f.flush();memory_rows+=1
            assert both["old"]==both["new"]
assert memory_rows==168

# Balanced same-ELF timing; identical rounds and inputs, no post hoc rows.
# Mutation normalization is per owner operation; read/flat normalization is
# per visited row, empty flat per probe. Zero schedstat CPU invalid, wall kept.
rows=0;zeros=0;invalid=0;short=0;overaccounted=0
CPU_FLOOR_NS=20_000_000
with (dest/"raw.csv").open("x",newline="") as f:
    w=csv.writer(f)
    w.writerow(["shape","rows","phase","trial","position","label","variant","rounds","units","cpu_ns","wall_ns","checksum","cpu_valid"])
    for shape,n,op,rounds in plan:
        expected=None
        if op=="flat":units=max(1,n)*rounds
        elif op=="iterate":units=n*rounds
        elif op=="range":units=min(64,n)*rounds
        else:units=rounds
        for trial in range(9):
            for pos,label in enumerate(orders[trial%3]):
                variant="new" if label=="B" else "old"
                out=invoke("bench",shape,n,op,variant,rounds).splitlines()
                assert len(out)==1
                x=out[0].split(",")
                assert len(x)==10 and x[:6]==["BENCH",shape,str(n),op,variant,str(rounds)]
                calls,c,wall,h=map(int,x[6:])
                assert calls==units and c>=0 and wall>0 and h>=0
                if expected is None:expected=h
                assert expected==h
                if op=="prepend-page":assert h==(page_parity[n][0]*rounds)%(1<<64)
                too_short=c<CPU_FLOOR_NS or wall<CPU_FLOOR_NS
                too_large=c>wall*1.10+1_000_000
                cpu_valid=not too_short and not too_large
                invalid+=int(not cpu_valid);short+=int(too_short);overaccounted+=int(too_large)
                w.writerow([shape,n,op,trial,pos,label,variant,rounds,calls,c,wall,h,int(cpu_valid)]);f.flush()
                rows+=1;zeros+=int(c==0)
assert rows==len(plan)*9*3
assert group_stats["cleanups"]==1+len(shapes)*4+rows and group_stats["live_members_after_cleanup"]==0,group_stats
guard();verify_inputs()
if repeat_mode:assert verify_primary()==primary_receipt
manifest={"status":"complete","mode":"primary"if primary_mode else"focused-repeat","base":r["base"],"elf_sha256":elfsha,"build_receipt_sha256":receipt_sha,
    "runner_sha256":runner_sha,"guard_sha256":guard_sha,"helper_sha256":helper_sha,"primary_manifest_sha256":primary_receipt,
    "prior_build_receipt_sha256":r["prior_build_receipt_sha256"],"cpu":cpu,
    "layout_wire_old_cursor_core_block_archive":layout,"shapes":shapes,"plan":plan,"orders":orders,
    "rows":rows,"zero_cpu_rows":zeros,"invalid_cpu_rows":invalid,"short_cpu_rows":short,"overaccounted_cpu_rows":overaccounted,
    "cpu_valid_rule":"whole sample CPU and wall >=20ms and CPU <=1.10*wall+1ms; otherwise CPU invalid even if nonzero, wall retained; all three samples needed for CPU pair",
    "logical_capacity_rows":memory_rows,"kernel_file_cap":sup.RUN_FILE_CAP,"polled_aggregate_log_cap":sup.RUN_LOG_CAP,
    "own_group_cleanup":group_stats,
    "parity_sha256":sha(dest/"parity.log"),"raw_sha256":sha(dest/"raw.csv"),
    "logical_capacity_sha256":sha(dest/"logical-capacity.csv"),"initial_resources":initial,
    "resource_minima":minima,"initial_cgroup_memory":initial_cgroup,"final_cgroup_memory":cgroup_memory(),"elapsed_s":time.monotonic()-t0,
    "scope":"Physical owner phase only, exact wire/old source fragments, independent packed prototype. No full Thread/live slide/anchor/renderer/native UI. Flat control uses one literal function both labels, not integration proof. Actual logical capacities/owners, not malloc calls or PSS; CPU below floor or overaccounted invalid even if nonzero. No automatic repeat."}
(dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n");print(json.dumps(manifest))
