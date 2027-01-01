#!/usr/bin/env python3
"""Exact isolated V2 traversal-certificate phase, one fresh process per case; no compiler."""
import hashlib,json,math,os,re,runpy,signal,sys,time
from pathlib import Path

HERE=Path(__file__).resolve().parent
os.chdir(HERE)
assert HERE.name=="desktop-gpui-dispatch-hit-test-witness-v2-1-phase-20270101" and sys.dont_write_bytecode
assert len(sys.argv)==5 and sys.argv[1]=="--explicit-measurement-grant"
cpu=int(sys.argv[2]);elf_sha=sys.argv[3];dest=Path(sys.argv[4]).resolve()
assert cpu in os.sched_getaffinity(0) and not dest.exists() and dest.parent==HERE
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
assert sha("phase.py")=="1204fbd990d99168b605b3c662709d0fcaa515e04d92aafdd7dac45d40585a3e"
phase=runpy.run_path(str(HERE/"phase.py"))
M=phase["M"];resources=phase["resources"];stage=phase["stage"];verify_vendor=phase["verify_vendor"]
admission=phase["admission"];no_competitors=phase["no_competitors"]
supervise=phase["supervise"];private_env=phase["private_env"]
check_source=phase["check"]
no_competitors()
initial=admission()
receipt_sha=sha("build-receipt.json")
receipt=json.loads(Path("build-receipt.json").read_text())
assert receipt["status"]=="complete" and receipt["base"]=="0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6" and receipt["pin_base"]=="d8be13bd603ce4307ec108d38172403882690790"
assert receipt["product_sha256"]=="8feef32d0151d01c3495c64fd2a4297ae83a041510ba1ee6fb156854e7d889b8"
assert receipt["fixture_sha256"]=="abdfe8be3f9c539936db01779a44a8fb3e0435801af12e8df675e57fee8ed8e6"
assert receipt["pins_sha256"]=="0781ebce1a32246a4956d3b47072f20c581d17e16d95b07979cc248d68d38b77"
assert receipt["resolver_evidence_sha256"]=="687595bf43cc1c873aace96a5e507440877b1ea9c820a2f2a34c62ffea16df9d"
assert receipt["compile_evidence_sha256"]=="a98ae31387ca2acdfceec86d243021a4f760330e44219c4d6664973f285d2879"
assert receipt["v2_evidence_sha256"]=="cac2cdb40574ca1eea17fc799aac1275b306f8072f4230943b0c008906f4fff7" and receipt["supervision_sha256"]=="537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a"
assert receipt["elf"]["sha256"]==elf_sha
assert [(r["step"],r["exit"],r["stop"]) for r in receipt["records"]]==[(n,0,None) for n in ("lock","metadata","tree","release","symbols","disassembly")]
assert all(r["outer_signal"] is None and r["own_group_cleanup"]["leader_rc"]==0
           and not any(r["own_group_cleanup"][k] for k in ("live_before","live_after","inspection_errors","kill_errors"))
           for r in receipt["records"])
elf=Path(receipt["elf"]["path"])
assert elf==Path("target/release/dispatch-hit-test-phase")
def check_file(path,e):
    check_source(path,e["sha256"])
    assert Path(path).stat().st_size==e["bytes"]
def proof():
    assert sha("build-receipt.json")==receipt_sha
    assert sha("materialization.json")==receipt["materialization_sha256"]
    assert sha("vendor-manifest.json")==receipt["vendor_manifest_sha256"]
    _,plan,pins=stage()
    evidence,meta,tree=phase["resolver_evidence"](plan)
    compile_evidence,expected=phase["compile_evidence"](meta,tree)
    phase["prior_success"](meta,tree,compile_evidence,expected)
    assert receipt["resolver_evidence_sha256"]==phase["EVIDENCE"]
    assert receipt["compile_evidence_sha256"]==phase["COMPILE_EVIDENCE"]
    assert receipt["tree_only_artifact_features"]==compile_evidence["tree_only_no_artifacts"]
    verify_vendor(pins)
    assert sha("Cargo.lock")==receipt["lock"]["sha256"]==evidence["expected_lock_sha256"]
    assert set(receipt["logs"])=={"lock.log","lock.stderr","metadata.json","metadata.stderr","tree.log","tree.stderr","build.jsonl","build.stderr","symbols.txt","symbols.stderr","disassembly.txt","disassembly.stderr"}
    for name,e in receipt["logs"].items():check_file(name,e)
    assert receipt["logs"]["symbols.txt"]["bytes"]>0 and receipt["logs"]["disassembly.txt"]["bytes"]>0
    for name,e in receipt["artifact_files"].items():check_file(name,e)
    check_file(elf,receipt["elf"])
    with elf.open("rb") as f:assert f.read(4)==b"\x7fELF"
    assert set(receipt["artifact_features"])==set(expected)
    for key,events in receipt["artifact_features"].items():
        assert events and all(sorted(e["features"])==sorted(expected[key]) for e in events)
    assert receipt["metadata_features"]==meta
    assert receipt["tree_features"]==tree=={**expected,**compile_evidence["tree_only_no_artifacts"]}
    assert {k:sorted(e["kind"] for e in events) for k,events in receipt["artifact_features"].items()}=={**compile_evidence["prior_compiler_artifact_kinds"],phase["ROOT"]:[["bin"]]}
    return receipt_sha,sha("vendor-manifest.json"),sha(elf),sha("Cargo.lock")
pre=proof()
assert pre[2]==elf_sha
no_competitors()
initial=admission()
minima=dict(initial);records=[];started=time.monotonic()
signal.signal(signal.SIGTERM,phase["interrupted"]);signal.signal(signal.SIGINT,phase["interrupted"])
dest.mkdir()
(dest/"tmp").mkdir();(dest/"home").mkdir()
env=private_env(home=dest/"home",tmp=dest/"tmp")
def execute(label,op,case,seconds):
    no_competitors()
    remaining=900-(time.monotonic()-started)
    assert remaining>0,"overall stage deadline"
    out,err=dest/(label+".log"),dest/(label+".stderr")
    supervise(label,["/usr/bin/taskset","-c",str(cpu),str(elf),op,case],out,err,
              min(seconds,remaining),env,minima,records,256*M//1024)
    assert err.stat().st_size==0
    return out.read_text().splitlines()
CASES=[
 ("ordinary-empty",0,50000),("ordinary-one-moved",1,50000),("ordinary-eight-burst",8,40000),
 ("ordinary32-warm",32,25000),("ordinary32-moved",32,25000),("threshold255-burst",255,4000),
 ("threshold256-burst",256,4000),("threshold256-moved",256,4000),("catalog1024-burst",1024,1500),
 ("catalog8193-burst",8193,160),("catalog8193-warm",8193,160),("catalog8193-moved",8193,160),
 ("catalog8193-frame-churn",8193,160),("catalog8193-mixed",8193,160),("clip8193-burst",8193,160),
 ("top-block1024-warm",1024,30000),("top-block1024-moved",1024,30000),("top-block8193-warm",8193,30000),
 ("top-block8193-moved",8193,30000),("scroll-block256-burst",256,4000),("spill1024-warm",1024,500),
 ("spill1024-moved",1024,500),("outside256",256,40000),("exit-reentry1024",1024,1500),
 ("nonfinite1024",1024,1500),("native256-warm",256,30000),("native1024-moved",1024,20000),
 ("fractional32-edge",32,25000),("fractional1024-edge",1024,1500),
 ("depth255-8193-warm",8193,1500),("depth255-8193-moved",8193,1500),
 ("depth256-8193-warm",8193,1500),("depth256-8193-moved",8193,1500),
 ("depth257-8193-burst",8193,1500),("partial-top8193-mixed",8193,160),
 ("native8193-burst",8193,30000),("outside0",0,40000),("outside8193",8193,40000),
]
ORDERS=[("A0","B","A1"),("B","A1","A0"),("A1","A0","B")]
PARITY=re.compile(r"parity (\S+) rows=(\d+) steps=(\d+) ids=(\d+) hover=(\d+)$")
TIMING=re.compile(r"time (\S+) pair=(\d+) arm=(A0|A1|B) events=(\d+) cpu_ns=([0-9.]+) wall_ns=([0-9.]+)$")
result={"status":"incomplete","elf_sha256":elf_sha,"build_receipt_sha256":receipt_sha,"cpu":cpu,
        "initial_resources":initial,"resource_minima":minima,"records":records,"cases":CASES,
        "process_scope":"One fresh parity process + one fresh process per case, 27 balanced intra-process timing samples per case; not 1026 fresh processes."}
try:
    parity=execute("parity","parity","all",60)
    assert len(CASES)==38 and len(parity)==39 and parity[0].startswith("layout phase-only ")
    for line,(name,rows,_) in zip(parity[1:],CASES):
        m=PARITY.fullmatch(line)
        assert m and m.group(1)==name and int(m.group(2))==rows and int(m.group(3))==72
        assert int(m.group(4))>=int(m.group(5))
    count=0
    for case_no,(name,rows,reps) in enumerate(CASES):
        timed=execute("case-"+name,"time",name,120)
        assert len(timed)==29 and timed[0]==parity[0] and timed[1]==parity[case_no+1]
        i=2
        for pair in range(9):
            for arm in ORDERS[pair%3]:
                m=TIMING.fullmatch(timed[i]);i+=1
                assert m and m.group(1)==name and int(m.group(2))==pair and m.group(3)==arm
                assert int(m.group(4))==reps*18
                for text in m.group(5,6):
                    v=float(text);assert math.isfinite(v) and v>0
                count+=1
        assert i==len(timed)
    assert count==1026 and len(records)==39
    assert all(r["outer_signal"] is None and r["own_group_cleanup"]["leader_rc"]==0
               and not any(r["own_group_cleanup"][k] for k in ("live_before","live_after","inspection_errors","kill_errors"))
               for r in records)
    assert proof()==pre
    now=resources()
    assert now["workspace"]>=1024*M and now["tmp"]>=512*M and now["mem"]>=2048*M
    assert time.monotonic()-started<=900
    result.update(status="complete",timing_rows=count,fresh_processes=39,parity_steps=2736,
                  layout=parity[0],scope="Isolated raw hit test and modeled finalized frame swap only; no actual event listeners/layout/GPU/FPS/PSS or allocation measurement.")
except BaseException as exc:
    result["status"]="failed";result["error"]=repr(exc)
    raise
finally:
    result["raw_files"]={p.name:{"sha256":sha(p),"bytes":p.stat().st_size}
                         for p in sorted(dest.iterdir()) if p.is_file()}
    with (dest/"receipt.json").open("x") as f:json.dump(result,f,indent=2);f.write("\n")
print(json.dumps(result))
