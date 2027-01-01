#!/usr/bin/env python3
"""Separate guarded System phase; never compile or use Cargo."""
import base64,csv,hashlib,json,os,shutil,signal,statistics,subprocess,sys,tempfile,time
from pathlib import Path
here=Path(__file__).resolve().parent;os.chdir(here)
assert here.name=="android-packed-archive-v2a-2bee-phase"
grants={"--explicit-system-only-fast-gate-grant":"fast-gate",
    "--explicit-system-only-full-a-after-gate-go-grant":"full-a",
    "--explicit-system-only-full-b-after-gate-go-grant":"full-b",
    "--explicit-system-only-cycles-after-gate-go-grant":"cycles"}
assert len(sys.argv)>=5 and sys.argv[1] in grants
mode=grants[sys.argv[1]]
prior_modes={"fast-gate":(),"full-a":("fast-gate",),"full-b":("fast-gate","full-a"),"cycles":("fast-gate","full-a","full-b")}[mode]
assert len(sys.argv)==5+len(prior_modes)
cpu=int(sys.argv[2]);elfsha=sys.argv[3];dest=Path(sys.argv[4]).resolve()
prior_dirs=dict(zip(prior_modes,(Path(x).resolve()for x in sys.argv[5:])))
assert cpu in os.sched_getaffinity(0) and not dest.exists()
assert dest.parent==here
assert len(set(prior_dirs.values()))==len(prior_modes)
assert all(d.parent==here and d!=dest and d.is_dir()for d in prior_dirs.values())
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
assert r["status"]=="complete" and r["revision"]=="V2A hybrid flat/packed owner plus block folds"
assert r["base"]=="2bee191c3fa581e07a4e601913272ae873f3b685" and r["exit"]==0 and r["stop"] is None
assert r["source"]["packed_archive.rs"]=="671e4d82dea2d70cbb715fa7d81f9065ba5a24d6ffd2e3ae3583214935d6e55a"
assert r["source"]["hybrid_archive.rs"]=="94d2e24f944cf3a6bec7184ccd32b7318b8ba6cd0fd411a7cd29afd748ac1eaa"
assert r["source"]["fixture.rs"]=="ff3526b233c5f6429e6669d31646e825d8f8dcd04d796473cb4e1b25bb073f86"
assert r["source"]["old_phase.rs"]=="cc2c2db62b63933ccbd13f2128b493698a0e7d404532c693b768ed53b4d2753f"
assert r["source"]["phase_supervision.py"]==helper_sha
assert r["prior_build_receipt_sha256"]=="aad485382b616f01b09e382a98fed3210f0ba1d6fe8f3b0d684dbb925f298f4b"
guard_sha="55f75b21fa2947c1e4081b18db26f4f3738fc658cc0cbf106ccead1c66a9bac2"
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

shapes=[["plain",0],["plain",1],["plain",100],["plain",5000],["plain",50000],["tool",15],["tool",16],["tool",99],["tool",100],["tool",5000],["tool",50000],["mixed",5000],["full",5000],["unicode",100],["plain",4095],["plain",4096],["plain",4097],["tool",4095],["tool",4096],["tool",4097],["full",4096],["full",4097]]
plans={"fast-gate":[["plain",0,"flat",8000000],["plain",100,"flat",80000],["plain",0,"append",200000],["plain",1,"append",120000],["plain",1,"prepend",120000],["plain",100,"append",2000],["plain",100,"prepend",2000],["plain",100,"iterate",80000],["plain",100,"range",80000],["plain",100,"rewind",2000],["tool",15,"append",12000],["tool",100,"append",2000],["tool",100,"iterate",80000],["tool",100,"range",80000],["tool",15,"prepend-page",1739],["tool",16,"prepend-page",1724],["tool",99,"prepend-page",1005],["tool",100,"prepend-page",1000],["plain",50000,"append",3],["plain",50000,"prepend",3],["plain",50000,"iterate",120],["plain",50000,"range",120000],["plain",50000,"rewind",3],["tool",50000,"append",3],["tool",50000,"prepend",3],["tool",50000,"iterate",120],["tool",50000,"range",120000],["tool",50000,"rewind",3],["full",5000,"append",16],["full",5000,"range",120000],["full",5000,"rewind",16],["unicode",100,"append",1024],["unicode",100,"range",80000],["plain",3996,"cross-append100",40],["plain",3996,"cross-prepend100",40],["plain",4096,"cross-append1",40],["plain",4096,"cross-prepend1",40],["tool",4090,"cross-append100",40],["tool",4090,"cross-prepend100",40],["full",4096,"cross-append1",40],["full",4096,"cross-prepend1",40],["plain",0,"post-rewind-append",40],["plain",1,"post-rewind-append",40],["plain",1,"post-rewind-prepend",40],["plain",100,"post-rewind-iterate",200000],["plain",100,"post-rewind-range",100000],["tool",100,"post-rewind-append",40],["tool",100,"post-rewind-prepend",40],["tool",100,"post-rewind-range",100000],["full",100,"post-rewind-append",40],["full",100,"post-rewind-range",100000],["mixed",4097,"late-dense-append",40],["mixed",4197,"late-dense-range",100000],["mixed",4197,"late-dense-rewind",40],["plain",1,"post-rewind-append-cycle",100000],["plain",1,"post-rewind-prepend-cycle",100000],["tool",100,"post-rewind-append-cycle",100000],["tool",100,"post-rewind-prepend-cycle",100000],["full",100,"post-rewind-append-cycle",100000],["full",100,"post-rewind-prepend-cycle",100000]],"full-a":[["plain",0,"flat",8000000],["plain",100,"flat",80000],["plain",0,"append",200000],["plain",1,"append",120000],["plain",1,"prepend",120000],["plain",100,"append",2000],["plain",100,"prepend",2000],["plain",100,"iterate",80000],["plain",100,"range",80000],["plain",100,"rewind",2000],["tool",15,"append",12000],["tool",100,"append",2000],["tool",100,"iterate",80000],["tool",100,"range",80000],["tool",15,"prepend-page",1739],["tool",16,"prepend-page",1724],["tool",99,"prepend-page",1005],["tool",100,"prepend-page",1000],["plain",5000,"append",20],["plain",5000,"prepend",20],["plain",5000,"iterate",1200],["plain",5000,"range",120000],["plain",5000,"rewind",20],["plain",50000,"append",3],["plain",50000,"prepend",3],["plain",50000,"iterate",120],["plain",50000,"range",120000],["plain",50000,"rewind",3],["tool",50000,"append",3],["tool",50000,"prepend",3],["tool",50000,"iterate",120],["tool",50000,"range",120000],["tool",50000,"rewind",3],["mixed",5000,"iterate",1200],["mixed",5000,"range",120000],["full",5000,"append",16],["full",5000,"range",120000],["full",5000,"rewind",16],["unicode",100,"append",1024],["unicode",100,"range",80000]],"full-b":[["plain",3996,"cross-append100",40],["plain",3996,"cross-prepend100",40],["plain",4095,"cross-append1",40],["plain",4095,"cross-prepend1",40],["plain",4096,"cross-append1",40],["plain",4096,"cross-prepend1",40],["plain",4090,"cross-append100",40],["plain",4090,"cross-prepend100",40],["tool",3996,"cross-append100",40],["tool",3996,"cross-prepend100",40],["tool",4095,"cross-append1",40],["tool",4095,"cross-prepend1",40],["tool",4096,"cross-append1",40],["tool",4096,"cross-prepend1",40],["tool",4090,"cross-append100",40],["tool",4090,"cross-prepend100",40],["full",3996,"cross-append100",40],["full",3996,"cross-prepend100",40],["full",4095,"cross-append1",40],["full",4095,"cross-prepend1",40],["full",4096,"cross-append1",40],["full",4096,"cross-prepend1",40],["full",4090,"cross-append100",40],["full",4090,"cross-prepend100",40],["plain",0,"post-rewind-append",40],["plain",0,"post-rewind-prepend",40],["plain",1,"post-rewind-append",40],["plain",1,"post-rewind-prepend",40],["plain",100,"post-rewind-append",40],["plain",100,"post-rewind-prepend",40],["plain",1,"post-rewind-iterate",10000000],["plain",1,"post-rewind-range",3000000],["plain",100,"post-rewind-iterate",200000],["plain",100,"post-rewind-range",100000],["tool",0,"post-rewind-append",40],["tool",0,"post-rewind-prepend",40],["tool",1,"post-rewind-append",40],["tool",1,"post-rewind-prepend",40],["tool",100,"post-rewind-append",40],["tool",100,"post-rewind-prepend",40],["tool",1,"post-rewind-iterate",10000000],["tool",1,"post-rewind-range",3000000],["tool",100,"post-rewind-iterate",200000],["tool",100,"post-rewind-range",100000],["full",0,"post-rewind-append",40],["full",0,"post-rewind-prepend",40],["full",1,"post-rewind-append",40],["full",1,"post-rewind-prepend",40],["full",100,"post-rewind-append",40],["full",100,"post-rewind-prepend",40],["full",1,"post-rewind-iterate",10000000],["full",1,"post-rewind-range",3000000],["full",100,"post-rewind-iterate",200000],["full",100,"post-rewind-range",100000],["mixed",4097,"late-dense-append",40],["mixed",4197,"late-dense-range",100000],["mixed",4197,"late-dense-rewind",40]],"cycles":[["plain",0,"post-rewind-append-cycle",100000],["plain",0,"post-rewind-prepend-cycle",100000],["plain",1,"post-rewind-append-cycle",100000],["plain",1,"post-rewind-prepend-cycle",100000],["plain",100,"post-rewind-append-cycle",100000],["plain",100,"post-rewind-prepend-cycle",100000],["tool",0,"post-rewind-append-cycle",100000],["tool",0,"post-rewind-prepend-cycle",100000],["tool",1,"post-rewind-append-cycle",100000],["tool",1,"post-rewind-prepend-cycle",100000],["tool",100,"post-rewind-append-cycle",100000],["tool",100,"post-rewind-prepend-cycle",100000],["full",0,"post-rewind-append-cycle",100000],["full",0,"post-rewind-prepend-cycle",100000],["full",1,"post-rewind-append-cycle",100000],["full",1,"post-rewind-prepend-cycle",100000],["full",100,"post-rewind-append-cycle",100000],["full",100,"post-rewind-prepend-cycle",100000]]}
trials_by_mode={"fast-gate":3,"full-a":9,"full-b":9,"cycles":9}
plan=plans[mode];trials=trials_by_mode[mode]
orders=[("A0","B","A1"),("B","A1","A0"),("A1","A0","B")]
assert len(shapes)==22
assert [len(plans[x])for x in ("fast-gate","full-a","full-b","cycles")]==[60,40,57,18]
assert len({tuple(x)for x in plans["full-a"]+plans["full-b"]})==97
assert all(x in plans["full-a"]+plans["full-b"]+plans["cycles"] for x in plans["fast-gate"])
def keep(n):return 0 if n<=1 else min(n//8+3,n-1)
def requested_mode(n):return "packed"if n>4096 else"flat"
def verify_previous():
    verified={}
    evidence=None
    for prior_mode,d in prior_dirs.items():
        mp=d/"manifest.json";mh=sha(mp);z=json.loads(mp.read_text())
        assert z["status"]=="complete" and z["mode"]==prior_mode and z["plan"]==plans[prior_mode]
        assert z["elf_sha256"]==elfsha and z["build_receipt_sha256"]==receipt_sha and z["runner_sha256"]==runner_sha
        assert z["guard_sha256"]==guard_sha and z["helper_sha256"]==helper_sha and z["base"]==r["base"]
        assert z["trials_per_case"]==trials_by_mode[prior_mode] and z["rows"]==len(plans[prior_mode])*trials_by_mode[prior_mode]*3
        assert z["prior_manifests"]==verified
        assert z["logical_capacity_rows"]==264 and z["parity_lines"]==102
        assert z["own_group_cleanup"]=={"cleanups":z["rows"]+89,"groups_signaled":z["rows"]+89,
            "live_members_before_cleanup":0,"live_members_after_cleanup":0}
        check(d/"raw.csv",z["raw_sha256"]);check(d/"parity.log",z["parity_sha256"])
        check(d/"logical-capacity.csv",z["logical_capacity_sha256"])
        e=(z["parity_sha256"],z["logical_capacity_sha256"],z["layout_wire_old_cursor_core_block_archive_hybrid"])
        if evidence is None:evidence=e
        else:assert evidence==e
        if prior_mode=="fast-gate":
            # A clear predeclared adverse control is an automatic STOP, never
            # an auto-accept. Otherwise root still must grant after review.
            assert z["gate_kill_candidates"]==[],z["gate_kill_candidates"]
        verified[prior_mode]=mh
    return verified,evidence
prior_receipts,prior_evidence=verify_previous()
dest.mkdir()
parity=invoke("parity")
# Preserve actual successful child stdout even if schema validation fails.
(dest/"parity.log").write_text(parity)
lines=parity.splitlines()
assert len(lines)==102 and lines[0].startswith("LAYOUT,")
layout=list(map(int,lines[0].split(",")[1:]));assert len(layout)==7 and layout[:6]==[472,32,56,80,200,40] and layout[6]>0
parity_by={}
i=1
for shape,n in shapes:
    for direction in ("append","prepend"):
        f=lines[i].split(",");i+=1
        assert f[:4]==["PARITY",shape,str(n),direction] and len(f)==7 and f[6]==requested_mode(n)
        parity_by[(shape,n,direction)]=tuple(map(int,f[4:6]))
    assert parity_by[(shape,n,"append")]==parity_by[(shape,n,"prepend")]
page_parity={}
for n in (15,16,99,100):
    f=lines[i].split(",");i+=1
    assert len(f)==5 and f[:3]==["PAGE_PARITY","tool",str(n)]
    page_parity[n]=tuple(map(int,f[3:]))
assert lines[i]=="MUTATION,both-ends,rewind,clear,exact";i+=1
cross_parity={}
for shape in ("plain","tool","full"):
    for n,count in ((3996,100),(4095,1),(4096,1),(4090,100)):
        for direction in ("append","prepend"):
            f=lines[i].split(",");i+=1
            assert len(f)==8 and f[:6]==["CROSS_PARITY",shape,str(n),str(count),direction,requested_mode(n+count)]
            cross_parity[shape,n,"cross-"+direction+str(count)]=tuple(map(int,f[6:]))
        assert cross_parity[shape,n,"cross-append"+str(count)]==cross_parity[shape,n,"cross-prepend"+str(count)]
rewind_parity={}
for shape in ("plain","tool","full"):
    for k in (100,1,0):
        f=lines[i].split(",");i+=1
        assert len(f)==9 and f[:4]==["REWIND_PARITY",shape,str(k),"flat"if k==0 else"packed"]
        first,common,append,prepend,combined=map(int,f[4:])
        assert combined==(append+prepend-first)%(1<<64)
        rewind_parity[shape,k]=(first,common,append,prepend,combined)
cycle_parity={}
for shape in ("plain","tool","full"):
    for k in (0,1,100):
        for direction in ("append","prepend"):
            f=lines[i].split(",");i+=1
            assert len(f)==6 and f[:5]==["CYCLE_PARITY",shape,str(k),direction,"200"]
            cycle_parity[shape,k,direction]=int(f[5])
            if direction=="append"or k==0:assert int(f[5])==rewind_parity[shape,k][0]
f=lines[i].split(",");i+=1
assert len(f)==5 and f[:3]==["LATE_DENSE_PARITY","4197","4095"]
late_dense=tuple(map(int,f[3:]))
assert i==len(lines)
assert len(parity_by)==44 and len(cross_parity)==24 and len(rewind_parity)==9 and len(cycle_parity)==18

# Logical allocation capacities, not malloc count/PSS. The literal Flat
# route additionally keeps exact old heap capacities until actual crossing.
memory_rows=0
with (dest/"logical-capacity.csv").open("x",newline="") as f:
    w=csv.writer(f)
    w.writerow(["shape","input_rows","variant","direction","stage","mode","rows","owner_inline","row_slots","row_bytes",
        "block_slots","block_bytes","column_slots","column_bytes","leaf_bytes","backing_owners","leaf_owners",
        "original_logical_policy_bytes","requested_backing_and_leaf_bytes"])
    for shape,n in shapes:
        for direction in ("append","prepend"):
            both={};all_caps={}
            for variant in ("old","new"):
                out=invoke("memory",shape,n,variant,direction).splitlines()
                assert len(out)==3,(shape,n,variant,direction,out)
                both[variant]={};all_caps[variant]={}
                for stage,line,count in zip(("active","rewind","clear"),out,(n,keep(n),0)):
                    x=line.split(",")
                    storage="packed"if variant=="new"and n>4096 and count>0 else"flat"
                    assert len(x)==20 and x[:7]==["METRIC",shape,str(n),variant,direction,stage,storage],line
                    vals=list(map(int,x[7:]));assert len(vals)==13 and min(vals)>=0 and vals[0]==count
                    rows,inline,row_slots,row_bytes,block_slots,block_bytes,column_slots,column_bytes,leaf,backing,owners,policy,requested=vals
                    assert inline==layout[1 if variant=="old"else 6]
                    assert row_slots>=rows and policy==rows*layout[0]+leaf
                    assert requested==row_bytes+block_bytes+column_bytes+leaf
                    if storage=="flat":assert not any((block_slots,block_bytes,column_slots,column_bytes)) and row_bytes==row_slots*layout[0]
                    else:assert row_bytes==row_slots*layout[3] and block_bytes==block_slots*layout[4]
                    if stage=="active":assert leaf==parity_by[(shape,n,direction)][1]
                    if stage=="clear":assert not any((rows,row_slots,row_bytes,block_slots,block_bytes,column_slots,column_bytes,leaf,backing,owners,policy,requested))
                    both[variant][stage]=(leaf,owners,policy)
                    all_caps[variant][stage]=vals[:1]+vals[2:] # hybrid inline owner measured separately
                    w.writerow(x[1:]);f.flush();memory_rows+=1
            assert both["old"]==both["new"]
            if n<=4096:assert all_caps["old"]==all_caps["new"],(shape,n,direction,all_caps)
assert memory_rows==264
evidence=(sha(dest/"parity.log"),sha(dest/"logical-capacity.csv"),layout)
if prior_evidence is not None:assert evidence==prior_evidence

# Balanced same-ELF timing. The fast gate is a predeclared 3-triple broad
# rejection screen, not an acceptance result. Comprehensive groups use 9.
rows=0;zeros=0;invalid=0;short=0;overaccounted=0;gate_kill=[]
CPU_FLOOR_NS=20_000_000
def checksum_oracle(shape,n,op,rounds):
    one=None
    if op=="prepend-page":one=page_parity[n][0]
    elif op.startswith("cross-"):one=cross_parity[shape,n,op][0]
    elif op=="post-rewind-append":one=rewind_parity[shape,n][2]
    elif op=="post-rewind-prepend":one=rewind_parity[shape,n][3]
    elif op=="post-rewind-iterate":one=rewind_parity[shape,n][1]
    elif op=="late-dense-append":one=late_dense[0]
    elif op=="late-dense-rewind":one=late_dense[1]
    elif op=="post-rewind-append-cycle"or(op=="post-rewind-prepend-cycle"and n==0):
        return rewind_parity[shape,n][0]
    return None if one is None else (one*rounds)%(1<<64)
def kill_candidate(triples,metric):
    if metric=="cpu"and not all(x[2]for t in triples for x in t.values()):return None
    index=0 if metric=="cpu"else 1
    triples=[{k:v[index]for k,v in t.items()}for t in triples]
    paired=statistics.median((2*t["B"]/(t["A0"]+t["A1"])-1)*100 for t in triples)
    aa=statistics.median(200*abs(t["A0"]-t["A1"])/(t["A0"]+t["A1"])for t in triples)
    if all(t["B"]>max(t["A0"],t["A1"])for t in triples)and paired>=10 and paired>aa:
        return {"metric":metric,"paired_adverse_pct":paired,"aa_pct":aa,"above_both":len(triples)}
    return None
with (dest/"raw.csv").open("x",newline="") as f:
    w=csv.writer(f)
    w.writerow(["shape","rows","phase","trial","position","label","variant","rounds","units","cpu_ns","wall_ns","checksum","cpu_valid"])
    for shape,n,op,rounds in plan:
        expected=None;oracle=checksum_oracle(shape,n,op,rounds);triples=[]
        if op=="flat":units=max(1,n)*rounds
        elif op in ("iterate","post-rewind-iterate"):units=n*rounds
        elif op in ("range","post-rewind-range","late-dense-range"):units=min(64,n)*rounds
        else:units=rounds
        for trial in range(trials):
            trip={}
            for pos,label in enumerate(orders[trial%3]):
                variant="new" if label=="B" else "old"
                out=invoke("bench",shape,n,op,variant,rounds).splitlines()
                assert len(out)==1,out
                x=out[0].split(",")
                assert len(x)==10 and x[:6]==["BENCH",shape,str(n),op,variant,str(rounds)],x
                calls,c,wall,h=map(int,x[6:])
                assert calls==units and c>=0 and wall>0 and h>=0
                if expected is None:expected=h
                assert expected==h
                if oracle is not None:assert h==oracle,(shape,n,op,h,oracle)
                too_short=c<CPU_FLOOR_NS or wall<CPU_FLOOR_NS
                too_large=c>wall*1.10+1_000_000
                cpu_valid=not too_short and not too_large
                invalid+=int(not cpu_valid);short+=int(too_short);overaccounted+=int(too_large)
                w.writerow([shape,n,op,trial,pos,label,variant,rounds,calls,c,wall,h,int(cpu_valid)]);f.flush()
                rows+=1;zeros+=int(c==0);trip[label]=(c,wall,cpu_valid)
            triples.append(trip)
        # Same-function flat is a noise control; true crossing pays a one-time
        # migration and is reviewed separately for absolute/amortized cost.
        # All other ordinary/long/dense/rewind phases are hard kill controls.
        crossing=op.startswith("cross-")and n+(100 if op.endswith("100")else 1)>4096
        if mode=="fast-gate"and op!="flat"and not crossing:
            for metric in ("wall","cpu"):
                q=kill_candidate(triples,metric)
                if q is not None:gate_kill.append({"case":[shape,n,op,rounds],**q})
assert rows==len(plan)*trials*3
assert group_stats["cleanups"]==1+len(shapes)*4+rows and group_stats["groups_signaled"]==group_stats["cleanups"] and group_stats["live_members_before_cleanup"]==group_stats["live_members_after_cleanup"]==0,group_stats
guard();verify_inputs()
assert verify_previous()==(prior_receipts,prior_evidence)
manifest={"status":"complete","mode":mode,"base":r["base"],"elf_sha256":elfsha,"build_receipt_sha256":receipt_sha,
    "runner_sha256":runner_sha,"guard_sha256":guard_sha,"helper_sha256":helper_sha,"prior_manifests":prior_receipts,
    "prior_build_receipt_sha256":r["prior_build_receipt_sha256"],"cpu":cpu,
    "layout_wire_old_cursor_core_block_archive_hybrid":layout,"shapes":shapes,"plan":plan,"orders":orders,"trials_per_case":trials,
    "rows":rows,"zero_cpu_rows":zeros,"invalid_cpu_rows":invalid,"short_cpu_rows":short,"overaccounted_cpu_rows":overaccounted,
    "cpu_valid_rule":"whole sample CPU and wall >=20ms and CPU <=1.10*wall+1ms; otherwise CPU invalid even if nonzero, wall retained; all three samples needed for CPU pair",
    "gate_kill_candidates":gate_kill,
    "gate_rule":"Fast gate only: wall (or all 3 valid CPU triples), candidate worse than both old in all 3 triples, median paired regression >=10% and > median A/A spread. Except literal flat noise and true once-per-epoch transitions, which still retain all data for separate cost review. Clear adverse blocks all further modes. Empty list is not acceptance; require independent full review and explicit root grant.",
    "logical_capacity_rows":memory_rows,"parity_lines":len(lines),"kernel_file_cap":sup.RUN_FILE_CAP,"polled_aggregate_log_cap":sup.RUN_LOG_CAP,
    "own_group_cleanup":group_stats,
    "parity_sha256":evidence[0],"raw_sha256":sha(dest/"raw.csv"),
    "logical_capacity_sha256":evidence[1],"initial_resources":initial,
    "resource_minima":minima,"initial_cgroup_memory":initial_cgroup,"final_cgroup_memory":cgroup_memory(),"elapsed_s":time.monotonic()-t0,
    "scope":"Hybrid physical archive owner feasibility only. Old flat through 4096, one bounded cutover, no Thread/live slide/anchor/renderer/native UI integration. Same-function flat noise is not integration proof. Logical backing/leaf capacities, not malloc calls/PSS. No automatic next mode; fast gate is not acceptance."}
(dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n");print(json.dumps(manifest))
