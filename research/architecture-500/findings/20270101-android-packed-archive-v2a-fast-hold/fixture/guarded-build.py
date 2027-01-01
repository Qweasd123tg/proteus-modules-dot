#!/usr/bin/env python3
"""One guarded rustc link of isolated packed archive phase. Reuse actual
authenticated/pinned OlderFooter V1.1 Linux artifacts, no Cargo/network,
product edits, cache writes, dependency rebuild, executable run or retry.
"""
import hashlib,json,os,shutil,signal,subprocess,sys,time
from pathlib import Path
here=Path(__file__).resolve().parent;os.chdir(here)
assert here.name=="android-packed-archive-v2a-2bee-phase"
assert sys.argv[1:]==["--explicit-system-only-compile-grant"]
assert not (set(subprocess.check_output(["ps","-eo","comm="],text=True).split()) & {"cargo","rustc","ld.lld","fixture-system"})
for n in ["fixture-system","build.log","build-receipt.json","symbols.txt","disassembly.txt","tmp","home"]:
    assert not Path(n).exists(),n
expected={
  "old_phase.rs": "cc2c2db62b63933ccbd13f2128b493698a0e7d404532c693b768ed53b4d2753f",
  "fixture.rs": "ff3526b233c5f6429e6669d31646e825d8f8dcd04d796473cb4e1b25bb073f86",
  "hybrid_archive.rs": "94d2e24f944cf3a6bec7184ccd32b7318b8ba6cd0fd411a7cd29afd748ac1eaa",
  "packed_archive.rs": "671e4d82dea2d70cbb715fa7d81f9065ba5a24d6ffd2e3ae3583214935d6e55a",
  "wire.rs": "fc64543cbb12c240b833eaba185a31eab10e31dd32cb54e8f9ff9288b9649871",
  "prefetch-source.rs": "9ad7779818135dbfb2ef9b0a2a7982ada7ca365ca3e6c133813d0e241767ec87",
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
def verify_prior():
    check(prior/"build-receipt.json",prior_sha)
    r=json.loads((prior/"build-receipt.json").read_text())
    assert r["status"]=="complete" and r["base"]=="2bee191c3fa581e07a4e601913272ae873f3b685"
    assert r["guard_revision"]=="V1.1-feature-evidence-only"
    assert r["elf"]["sha256"]=="ac98aa7e98fc4398ddb580b3482d01623e17c3f7a25d80c7aad626036518ee85"
    assert r["generated_lock"]["sha256"]=="e3a2547be34dd8cbcaa860194700d3ed747a384f7b6750326a895ae6116c1e86"
    assert r["vendor_manifest_sha256"]=="300b615b6721169f6b2be1e2f0b07370944524d9263f155be3005ffb83d7e1a4"
    assert r["actual_compiled_features"]==r["effective_linux_tree_features"]
    assert r["artifact_profile"]=={"opt_level":"s","debuginfo":0,"debug_assertions":False,"overflow_checks":False,"test":False}
    assert [(q["phase"],q["exit"],q["stop"]) for q in r["records"]]==[(n,0,None) for n in ("generate-lock","metadata-linux","tree-linux","tree-linux-features","serial-release")]
    for n,h in r["source"].items():check(prior/n,h)
    for n,v in r["logs"].items():check(prior/n,v["sha256"],v["bytes"])
    for n,v in r["artifact_files"].items():
        p=(prior/n).resolve(); assert p.is_relative_to(prior.resolve())
        check(p,v["sha256"],v["bytes"])
    assert len(r["artifact_files"])==15
    assert {v["package"] for v in r["artifact_files"].values()}=={"serde","serde_core","serde_derive","uuid","proc-macro2","quote","syn","unicode-ident"}
    check(prior/"Cargo.lock",r["generated_lock"]["sha256"],r["generated_lock"]["bytes"])
    check(prior/"vendor-manifest.json",r["vendor_manifest_sha256"])
    return r
r=verify_prior()
assert Path("wire.rs").read_bytes()==(prior/"wire.rs").read_bytes()
# Independent exact extraction identity checks, including original physical
# reserve/rotate and the precise wire leaf capacity function.
session=(prior/"source-inputs/before/session.rs").read_text().splitlines()
prefetch=Path("prefetch-source.rs").read_text().splitlines()
old=Path("old_phase.rs").read_text()
for lo,hi in [(528,535),(1072,1072),(1164,1177)]:
    assert "\n".join(session[lo-1:hi]) in old,(lo,hi)
assert "\n".join(session[1150-1:1160]).replace("page.messages","messages") in old
assert "\n".join(prefetch[77-1:98]) in old
assert session[707-1].strip()=="// but keep normal tail updates and small rewinds allocation-free." or any("rewound && self.rows.capacity() > self.rows.len().saturating_mul(2).max(1024)" in x for x in session[690-1:712])
link=r["actual_final_rustc_link"]["argv"]
rustc=Path(link[0]);assert rustc==here.parent/"toolchain-1.100.1/install/bin/rustc"
assert subprocess.check_output([rustc,"-vV"],text=True)==r["rustc"]
deps=[link[i+1] for i,x in enumerate(link) if x=="-L"]
externs=[link[i+1] for i,x in enumerate(link) if x=="--extern"]
assert len(deps)==2 and len(externs)==2
assert {x.split("=",1)[0]:str(Path(x.split("=",1)[1]).relative_to(prior)) for x in externs}==r["actual_final_rustc_link"]["direct_externs"]
for d in deps:
    assert d.startswith("dependency=") and Path(d.split("=",1)[1]).is_relative_to(prior)
for e in externs:assert Path(e.split("=",1)[1]).is_relative_to(prior)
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
for v in deps:cmd+=["-L",v]
for v in externs:cmd+=["--extern",v]
cmd+=["-o",str(here/"fixture-system")]
receipt={"status":"incomplete","scope":"Standalone hybrid physical archive owner, System only; no Cargo, network or product/native/UI action.",
    "revision":"V2A hybrid flat/packed owner plus block folds","guard_sha256":self_sha,"base":r["base"],"source":expected,"prior_build_receipt_sha256":prior_sha,
    "prior_artifacts":r["artifact_files"],"actual_compiled_features":r["actual_compiled_features"],
    "rustc":r["rustc"],"cmd":cmd,"initial_resources":initial,"initial_cgroup_memory":initial_cgroup,
    "predecessor_source_only":{"fixture":"1a55193e9d77e9e22392590cadf433ed3ac27bf6704dd73035c65f8d2dae0435",
        "guard":"14d1465eb0907767d002826abbb085424ca2cb2413354e858dbfe68a73c28171",
        "runner":"49f4f34a4f1e9797f12be8a237f58b908ff3388cb7ddbb4e0e4893eb4e5d1a46"},
    "predecessor_v1_1":{"fixture":"d1176aad0c077602c9565c900a326dfeee55b419b46c5b21411b1ebaad78bfc0",
        "guard":"63f9662d493cccdc93d9e38f3c7178769db77aadafb2f94fc03688c67de12b9f",
        "runner":"a2c940acf708d3b93ef8b679800939075417b3adc3275be3951d6f1043caa141"},
    "predecessor_v1_2_1":{"fixture":"d1176aad0c077602c9565c900a326dfeee55b419b46c5b21411b1ebaad78bfc0",
        "guard":"3720ea514aea80b621519a0f15b0be00ef5a11d5b2fb029f56f3ffc113c766c5",
        "runner":"8baaa4115b2849ccb5540b66f2c3c78a53951fa72dd04a10ad0e7450166311c4",
        "build_receipt":"89c1b85ac83005a16fcbb249a5e51be6fa83a94435535675b4b6c1a77887ed2b",
        "elf":"142d2e9fcc0a8b56b9b862ea397df2fd95f5a68641375229e7b6b3a649b61484",
        "first_parity_failure":"9449e47dbefc1e30165bc3cb6403535aa796fa850ad096a878dace630fe33ef5"},
    "predecessor_v1_2_2":{"fixture":"57d8663d591677e5a9333aba350bdb74b4f14b25db8f37db07d1517987a0948b",
        "guard":"177d09e06f3f61b786406b08f9e711d07a2b02c5d7930a30d86ecb0e6245fbf7",
        "runner":"bb0d2bda3d7d4c09933802404fbdcf1d4bc6637ed3cb48da1bdcdf44ee896285",
        "build_receipt":"87d1ecd26d1dd4242e42e37f916364fc70199db9f4b4a6edb55183b47547e454",
        "elf":"c6dd561dacccd9e4b6b61f9f6bbf6ac85d098894130c0db75f9d1c547e23839a",
        "hold_phase_manifest":"4b5482cae8ac7f9029d30312b23eac986f977082299ce345c15dc32359426c7f"}}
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
            _critical=False
            if _interrupt is not None:raise InterruptedError(f"outer signal {_interrupt}")
            while not sup.leader_exited(child):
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
        if any(x in name for x in ("scan_common","scan_full","prepend","append","truncate","compact_column","flat_live_control","bench","build","BlockRows","ArchiveIter","ArchiveV2","promote")):
            symbols.append(name)
    assert any("scan_common" in n for n in symbols) and any("scan_full" in n for n in symbols)
    assert 1<=len(symbols)<=200,len(symbols)
    with Path("disassembly.txt").open("xb"):pass
    for name in symbols:
        with Path("disassembly.txt").open("ab")as f:f.write(("=== "+name+" ===\n").encode())
        run_bounded(["objdump","-d","--disassemble="+name,str(elf)],"disassembly.txt",sup.DISASM_LOG_CAP,sup.DISASM_LOG_CAP,10,True)
    receipt.update(elf={"path":"fixture-system","sha256":sha(elf,sup.BUILD_FILE_CAP),"bytes":elf.stat().st_size},
        disassembled_symbols=symbols)
    verify_prior()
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
            logs={n:sup.evidence(n,cap) for n,cap in (("build.log",sup.BUILD_LOG_CAP),("symbols.txt",sup.SYMBOL_LOG_CAP),("disassembly.txt",sup.DISASM_LOG_CAP)) if Path(n).is_file()})
        Path("build-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    finally:
        _critical=False
print(json.dumps(receipt,indent=2))
