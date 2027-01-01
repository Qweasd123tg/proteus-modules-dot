#!/usr/bin/env python3
"""Separate, explicit measurement of the exact authenticated linked fixture.
One fresh Linux process per list/parity/timing/memory row, serial pinned CPU.
"""
import hashlib,json,math,os,runpy,signal,sys,time
from pathlib import Path
GUARD=Path(__file__).resolve().parent
assert GUARD.name=="desktop-gpui-immutable-layer-scratch-v1-3-guard" and not GUARD.is_symlink()
assert set(x.name for x in GUARD.iterdir())=={"phase.py","run.py"}
assert all(x.is_file() and not x.is_symlink() for x in GUARD.iterdir())
HERE=(GUARD.parent/"desktop-gpui-immutable-layer-scratch-v1-2-phase-20270101").resolve()
assert HERE.parent==GUARD.parent and HERE.name=="desktop-gpui-immutable-layer-scratch-v1-2-phase-20270101"
os.chdir(HERE)
assert sys.dont_write_bytecode and sys.flags.isolated
assert len(sys.argv)==6 and sys.argv[1]=="--explicit-measurement-grant"
cpu=int(sys.argv[2]);build_sha=sys.argv[3];elf_sha=sys.argv[4];dest=Path(sys.argv[5]).resolve()
assert cpu in os.sched_getaffinity(0) and not dest.exists() and dest.parent==HERE
def sha(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
assert sha(GUARD/"phase.py")=="c042533396386146115f30a6d4dfb339659bccea88b4941d68514783fa14eca6"
phase=runpy.run_path(str(GUARD/"phase.py"))
M=phase["M"];resources=phase["resources"];admission=phase["admission"];no_competitors=phase["no_competitors"]
stage=phase["stage"];verify_vendor=phase["verify_vendor"];lock_proof=phase["lock_proof"]
resolver_proof=phase["resolver_proof"];compiler_proof=phase["compiler_proof"]
supervise=phase["supervise"];private_env=phase["private_env"]
check=phase["check"]
no_competitors();initial=admission()
check("build-receipt.json",build_sha)
receipt=json.loads(Path("build-receipt.json").read_text())
assert receipt["status"]=="complete" and receipt["base"]==phase["BASE"]
assert receipt["guard_revision"]==phase["GUARD_REVISION"]
assert receipt["guard_phase_sha256"]==sha(GUARD/"phase.py") and receipt["guard_run_sha256"]==sha(GUARD/"run.py")
assert (receipt["materialization_sha256"],receipt["vendor_manifest_sha256"])==(phase["ACTUAL_SOURCE_RECEIPT"],phase["ACTUAL_VENDOR_RECEIPT"])
assert receipt["product_sha256"]==phase["PRODUCT"] and receipt["fixture_sha256"]==phase["FIXTURE"]
assert receipt["pins_sha256"]==phase["PINS"] and receipt["supervision_sha256"]==phase["SUPERVISION"]
assert receipt["elf"]["sha256"]==elf_sha
assert [(r["step"],r["exit"],r["stop"]) for r in receipt["records"]]==[(n,0,None) for n in ("lock","metadata","tree","release","symbols","disassembly")]
def clean_record(r):
    return r["outer_signal"] is None and r["own_group_cleanup"]["leader_rc"]==0 and not any(
        r["own_group_cleanup"][k] for k in ("live_before","live_after","inspection_errors","kill_errors"))
assert all(clean_record(r) for r in receipt["records"])
elf=Path(receipt["elf"]["path"])
assert elf==Path("target/release/immutable-layer-scratch-phase")
def check_file(path,e):
    check(path,e["sha256"]);assert Path(path).stat().st_size==e["bytes"]
def proof():
    check("build-receipt.json",build_sha)
    check(GUARD/"phase.py",receipt["guard_phase_sha256"])
    check(GUARD/"run.py",receipt["guard_run_sha256"])
    m,p,pins=stage(receipt["materialization_sha256"])
    verify_vendor(pins,receipt["materialization_sha256"],receipt["vendor_manifest_sha256"])
    assert lock_proof(pins)==receipt["lock"]
    _,pkg,features,tree,extras=resolver_proof(p,pins)
    assert (features,tree,extras)==(receipt["metadata_features"],receipt["tree_features"],receipt["metadata_only_features"])
    assert set(receipt["logs"])==set(phase["LOGS"])
    for name,e in receipt["logs"].items():check_file(name,e)
    assert receipt["logs"]["symbols.txt"]["bytes"] and receipt["logs"]["disassembly.txt"]["bytes"]
    arts,files,actual_elf,kinds=compiler_proof(pkg)
    assert (arts,files,actual_elf,kinds)==(receipt["artifact_features"],receipt["artifact_files"],receipt["elf"],receipt["compiler_events"])
    check_file(elf,receipt["elf"])
    return p,sha("materialization.json"),sha("vendor-manifest.json"),sha("Cargo.lock"),sha(elf)
pre=proof();plan=pre[0];cases=plan["cases"]
assert len(cases)==19 and len({c["case"] for c in cases})==19 and pre[-1]==elf_sha
ORDERS=[("A0","B","A1"),("B","A1","A0"),("A1","A0","B")]
minima=dict(initial);records=[];begin=time.monotonic()
signal.signal(signal.SIGTERM,phase["interrupted"]);signal.signal(signal.SIGINT,phase["interrupted"])
dest.mkdir();(dest/"tmp").mkdir();(dest/"home").mkdir()
env=private_env(home=dest/"home",tmp=dest/"tmp")
def execute(label,args,seconds):
    no_competitors()
    remaining=900-(time.monotonic()-begin)
    assert remaining>0,"overall stage deadline"
    out,err=dest/(label+".log"),dest/(label+".stderr")
    supervise(label,["/usr/bin/taskset","-c",str(cpu),str(elf),*args],out,err,min(seconds,remaining),env,minima,records,256*1024)
    assert err.stat().st_size==0
    return out.read_text().splitlines()
def numbers(xs):
    assert all(x.isdecimal() for x in xs)
    return [int(x) for x in xs]
def arm_label(arm):return "B" if arm=="B" else "A"
def arm_value(arm):return 1 if arm=="B" else 0
result={"status":"incomplete","base":phase["BASE"],"product_sha256":phase["PRODUCT"],"fixture_sha256":phase["FIXTURE"],
        "build_receipt_sha256":build_sha,"elf_sha256":elf_sha,"guard_revision":phase["GUARD_REVISION"],
        "guard_phase_sha256":receipt["guard_phase_sha256"],"guard_run_sha256":receipt["guard_run_sha256"],
        "cpu":cpu,"initial_resources":initial,
        "resource_minima":minima,"records":records,"cases":cases,"orders":ORDERS,
        "scope":"Isolated projected-record build, real sort, ownership freeze, held read and drop lifecycle; no native UI, rounded compilation, GPU, app PSS or FPS. Memory is fresh-process Pss_Anon/Rss/VmHWM and exact scratch/typed requested capacities, not application retention."}
try:
    listing=execute("list",["list"],30)
    assert listing==[f'{c["case"]},{c["n"]},{c["held"]},{c["drives"]}' for c in cases]
    parity=execute("parity",["parity"],60)
    assert len(parity)==21 and parity[-1]=="OWNER_CONTROLS_PASS"
    layout=parity[0].split(",");assert len(layout)==8 and layout[0]=="LAYOUT" and all(v>0 for v in numbers(layout[1:]))
    outcome={}
    for c,line in zip(cases,parity[1:-1]):
        fields=line.split(",")
        assert len(fields)==6 and fields[:2]==["PARITY",c["case"]]
        typed,a,b,d=numbers(fields[2:])
        if c["form"] in ("Root","Shared"):assert a==b
        else:assert b==0
        outcome[c["case"]]={"typed":typed,"a":a,"b":b,"digest":d}
    # Each arm is a separate process; pair order balanced 3 of each permutation.
    timed=0;memory=0
    for c in cases:
        name=c["case"];expected=outcome[name]
        for pair in range(9):
            for arm in ORDERS[pair%3]:
                label=f"time-{name}-{pair:02}-{arm}"
                rows=execute(label,["bench",name,arm_label(arm)],30)
                assert len(rows)==1
                q=rows[0].split(",")
                assert len(q)==7 and q[:2]==["BENCH",name]
                armno,drives,cpuns,wallns,d=numbers(q[2:])
                assert armno==arm_value(arm) and drives==c["drives"] and cpuns>0 and wallns>0
                assert d==(expected["digest"]*drives)&((1<<64)-1)
                timed+=1
    for c in cases:
        if c["form"]=="Root":continue
        name=c["case"];expected=outcome[name]
        for pair in range(9):
            for arm in ORDERS[pair%3]:
                label=f"mem-{name}-{pair:02}-{arm}"
                rows=execute(label,["memory",name,arm_label(arm)],30)
                assert len(rows)==1
                q=rows[0].split(",")
                assert len(q)==16 and q[:2]==["MEM",name]
                armno,held,scratch,typed,pa0,r0,h0,pa1,r1,h1,pa2,r2,h2,d=numbers(q[2:])
                assert armno==arm_value(arm) and held==c["held"]
                assert typed==expected["typed"]*held
                assert scratch==expected["b" if arm=="B" else "a"]*held
                assert d==(expected["digest"]*held)&((1<<64)-1)
                # Linux's sampled high-water accounting can differ from a
                # current RSS reading; record raw counters without inventing
                # monotonicity or a peak reduction.
                assert all(v>0 for v in (r0,h0,r1,h1,r2,h2))
                memory+=1
    assert (timed,memory,len(records))==(513,486,1001)
    assert all(clean_record(r) and r["exit"]==0 and r["stop"] is None for r in records)
    assert proof()==pre
    now=resources()
    assert now["workspace"]>=1024*M and now["tmp"]>=512*M and now["mem"]>=2048*M
    assert time.monotonic()-begin<=900
    result.update(status="complete",timing_rows=timed,memory_rows=memory,fresh_processes=len(records),parity_cases=len(outcome),layout=layout,parity=outcome)
except BaseException as exc:
    result["status"]="failed";result["error"]=repr(exc);raise
finally:
    result["raw_files"]={p.name:{"sha256":sha(p),"bytes":p.stat().st_size} for p in sorted(dest.iterdir()) if p.is_file()}
    with (dest/"receipt.json").open("x") as f:json.dump(result,f,indent=2);f.write("\n")
print(json.dumps({"status":result["status"],"timing_rows":result.get("timing_rows"),"memory_rows":result.get("memory_rows"),"receipt_sha256":sha(dest/"receipt.json")}))
