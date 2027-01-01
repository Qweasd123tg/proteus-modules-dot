#!/usr/bin/env python3
"""One guarded std-only rustc link of actual extracted Draft proxy paths.
No Cargo/network, product edits, cache writes, extra crates, runtime or retry.
"""
import hashlib,json,os,shutil,signal,subprocess,sys,time
if not __debug__:raise RuntimeError("assertion guards require normal Python")
from pathlib import Path
here=Path(__file__).resolve().parent;os.chdir(here)
assert here.name=="android-ime-edit-origin-v2-2bee-phase"
assert sys.argv[1:]==["--explicit-system-only-compile-grant"]
assert not (set(subprocess.check_output(["ps","-eo","comm="],text=True).split()) & {"cargo","rustc","ld.lld","fixture-system"})
for n in ["fixture-system","rustc-version.log","build.log","build-receipt.json","symbols.txt","disassembly.txt","tmp","home"]:
    assert not Path(n).exists(),n
expected={
  "draft-old.rs": "23f238cd6b475e6144ba4f9d3489266c047a5daffbd062ed1a839598c358eda7",
  "draft-new.rs": "6b70a0b4b969d38733e600eb9441309a3d733670f029f96331573425774485b5",
  "fixture.rs": "1c981240e6762ee14d66f7d72033a209dd4bcc6fba5985006aff2b4032e8e2ba",
  "phase_supervision.py": "537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"
}
def sha(p,cap=8*1024*1024):
    p=Path(p);assert p.is_file() and p.stat().st_size<=cap,(str(p),cap)
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()
def check(p,h,n=None):
    p=Path(p);assert p.is_file()
    if n is not None:assert p.stat().st_size==n,(str(p),n)
    assert sha(p,n if n is not None else 8*1024*1024)==h,(str(p),h)
for n,h in expected.items():check(n,h)
# The helper is imported only after exact source identity check.
assert not (here/"__pycache__").exists()
sys.dont_write_bytecode=True
import phase_supervision as sup
assert Path(sup.__file__).resolve()==here/"phase_supervision.py"
self_sha=sha(Path(__file__).resolve())
prior=here.parent/"android-older-footer-v1-1-2bee-phase"
prior_sha="aad485382b616f01b09e382a98fed3210f0ba1d6fe8f3b0d684dbb925f298f4b"
rustc=here.parent/"toolchain-1.100.1/install/bin/rustc"
RUSTC_SHA="4b5fa0c9e8728ad557ac46724cfeee63b8e5849dd3c3e93f9f21ff32967730df"
def verify_toolchain():
    check(prior/"build-receipt.json",prior_sha)
    r=json.loads((prior/"build-receipt.json").read_text())
    assert r["status"]=="complete" and r["base"]=="2bee191c3fa581e07a4e601913272ae873f3b685"
    assert r["actual_final_rustc_link"]["argv"][0]==str(rustc)
    check(rustc,RUSTC_SHA,647384)
    assert "release: 1.100.1\n"in r["rustc"] and "commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf\n"in r["rustc"]
    return r["rustc"]
pinned_version=verify_toolchain()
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
initial=resources()
assert initial["workspace"]>=2048*M and initial["tmp"]>=512*M and initial["mem"]>=3072*M,initial
minima=initial.copy();initial_cgroup=cgroup_memory()
Path("tmp").mkdir();Path("home").mkdir()
env=os.environ.copy()
for x in ("RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","CARGO_ENCODED_RUSTFLAGS","RUSTC_BOOTSTRAP"):env.pop(x,None)
env.update(TMPDIR=str(here/"tmp"),HOME=str(here/"home"),LC_ALL="C",LANG="C")
cmd=[str(rustc),"--crate-name","fixture_system","--edition=2024","fixture.rs","--crate-type","bin",
    "--emit=link","-C","opt-level=s","-C","panic=abort","-C","embed-bitcode=no","-C","codegen-units=16",
    "-C","debuginfo=0","-C","debug-assertions=no","-C","overflow-checks=no"]
cmd+=["-o",str(here/"fixture-system")]
receipt={"status":"incomplete","scope":"Standalone actual std-only Draft proxy source subset, not full native Android. No Cargo/new dependencies/product edit.",
    "revision":"IME edit-origin V2 inline-always after exact #1347","guard_sha256":self_sha,
    "base":"2bee191c3fa581e07a4e601913272ae873f3b685","source":expected,
    "draft_old_full_blob":"2ac0896fde0c810299463baeaa3434fe847a3391",
    "draft_new_full_blob":"03380c3ea689b951059a686c38cf8728ff708762",
    "composed_patch_sha256":"09cbcdc04570476d797c60bea24945f4026683ecc6c3b83949993549e08b68ea",
    "dependency_1347_sha256":"142d3c7604f8f66c29bd856f45b387f3adeba6aa45089d10354a3321559320fb",
    "prior_toolchain_receipt_sha256":prior_sha,
    "rustc":pinned_version,"rustc_sha256":RUSTC_SHA,"cmd":cmd,
    "initial_resources":initial,"initial_cgroup_memory":initial_cgroup}
t0=time.monotonic();records=[]
_interrupt=None;_critical=False
def terminate(sig,frame):
    global _interrupt
    _interrupt=sig
    if not _critical:raise InterruptedError(f"outer signal {sig}")
signal.signal(signal.SIGTERM,terminate);signal.signal(signal.SIGINT,terminate)
def sample():
    now=resources()
    for k,v in now.items():minima[k]=min(minima[k],v)
    assert now["workspace"]>=1024*M and now["tmp"]>=256*M and now["mem"]>=1024*M,now
    assert time.monotonic()-t0<150,"own overall build/diagnostic deadline"
    return now
def run_bounded(argv,log,cap,kernel_cap,timeout,append=False):
    global _critical
    if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
    before=sample();begin=time.monotonic();child=None;stop=None;cleanup=None
    limit=sup.limit_child_files(kernel_cap)
    with Path(log).open("ab"if append else"xb")as f:
        try:
            _critical=True
            child=subprocess.Popen(argv,stdout=f,stderr=subprocess.STDOUT,env=env,start_new_session=True,preexec_fn=limit)
            # Defer repeated external signals until this owned group is reaped.
            # Poll the pending flag while the leader remains unreaped.
            if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
            while not sup.leader_exited(child):
                if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
                sample()
                if time.monotonic()-begin>timeout:stop="timeout"
                elif os.fstat(f.fileno()).st_size>cap:stop="log_budget"
                if stop:break
                time.sleep(.2)
        finally:
            _critical=True
            try:
                if child is not None:cleanup=sup.cleanup_group(child)
            finally:
                _critical=False
        if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
        after=sample()
        if os.fstat(f.fileno()).st_size>cap:stop="log_budget"
        if time.monotonic()-begin>timeout:stop="timeout"
        if cleanup["inspection_errors"] or cleanup["kill_errors"]:stop="own_group_inspection_or_kill_failed"
        elif cleanup["live_after"]:stop="live_group_after_SIGKILL"
        elif stop is None and cleanup["live_before"]:stop="unexpected_live_descendants_after_leader_exit"
    record={"argv":list(map(str,argv)),"exit":child.returncode,"stop":stop,"wall_s":time.monotonic()-begin,
        "resources_before":before,"resources_after":after,"log":log,"log_bytes":Path(log).stat().st_size,
        "polled_log_cap":cap,"kernel_file_cap":kernel_cap,"own_group_cleanup":cleanup}
    records.append(record)
    assert child.returncode==0 and stop is None,record
    return record
try:
    run_bounded([str(rustc),"-vV"],"rustc-version.log",sup.SYMBOL_LOG_CAP,sup.SYMBOL_LOG_CAP,10)
    assert Path("rustc-version.log").read_text()==pinned_version
    b=run_bounded(cmd,"build.log",sup.BUILD_LOG_CAP,sup.BUILD_FILE_CAP,120)
    receipt.update(exit=b["exit"],stop=b["stop"],wall_s=b["wall_s"])
    elf=Path("fixture-system");assert elf.is_file() and elf.stat().st_size<=sup.BUILD_FILE_CAP
    with elf.open("rb")as f:assert f.read(4)==b"\x7fELF"
    run_bounded(["nm","-S","--defined-only",str(elf)],"symbols.txt",sup.SYMBOL_LOG_CAP,sup.SYMBOL_LOG_CAP,20)
    symbols=[]
    for line in Path("symbols.txt").read_text().splitlines():
        fields=line.split()
        if len(fields)!=4 or "fixture_system" not in fields[3]:continue
        name=fields[3]
        if any(x in name for x in ("proxy_transaction","edit_proxy_from_origin","from_utf16","nearby_composing_ranges","edit_resolved","timed","apply_proxy_edit","proxy_endpoints_after","proxy_ranges_from_origin")):
            symbols.append(name)
    assert any("proxy_transaction" in n for n in symbols) and any("edit_proxy_from_origin" in n for n in symbols)
    assert 1<=len(symbols)<=200,len(symbols)
    with Path("disassembly.txt").open("xb"):pass
    for name in symbols:
        with Path("disassembly.txt").open("ab")as f:f.write(("=== "+name+" ===\n").encode())
        run_bounded(["objdump","-d","--disassemble="+name,str(elf)],"disassembly.txt",sup.DISASM_LOG_CAP,sup.DISASM_LOG_CAP,10,True)
    receipt.update(elf={"path":"fixture-system","sha256":sha(elf,sup.BUILD_FILE_CAP),"bytes":elf.stat().st_size},
        disassembled_symbols=symbols)
    assert verify_toolchain()==pinned_version
    for n,h in expected.items():check(n,h)
    check(elf,receipt["elf"]["sha256"],receipt["elf"]["bytes"])
    check(Path(__file__).resolve(),self_sha)
    sample()
    receipt["status"]="complete"
except BaseException as e:
    receipt["failure"]=repr(e)
    raise
finally:
    _critical=True
    try:
        now=resources()
        for k,v in now.items():minima[k]=min(minima[k],v)
        receipt.update(resource_minima=minima,resources_after=now,final_cgroup_memory=cgroup_memory(),elapsed_s=time.monotonic()-t0,
            records=records,
            logs={n:sup.evidence(n,cap) for n,cap in (("rustc-version.log",sup.SYMBOL_LOG_CAP),("build.log",sup.BUILD_LOG_CAP),("symbols.txt",sup.SYMBOL_LOG_CAP),("disassembly.txt",sup.DISASM_LOG_CAP)) if Path(n).is_file()})
        Path("build-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    finally:
        _critical=False
print(json.dumps(receipt,indent=2))
