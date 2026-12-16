"""Exercise real launch_peaks CLI on self-generated content-free case receipts."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
PHASE="storage.display.projected_open"
BACKEND=(11,12)

def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")

def row(pid,ix,kind,phase,t,*,scope=None):
    return dict(id=ix,scope_id=scope,parent_scope_id=None,pid=pid,event=kind,phase=phase,
                elapsed_us=t,wall_time_ns=t*1000,rss_bytes=None,vm_hwm_bytes=None,
                glibc_allocator_totals_proxy=None,counts={})

def sample(pid,begin,t,seq):
    mem=[("backend","binary",begin),("modules","module",7),("modules","storage",3)]
    return dict(sequence=seq,type="sample",phase="first_launch" if pid==11 else "restart_launch",
                root_pid=77,root_start_ticks=400,wall_time_ns=t*1000,monotonic_ns=t*1000,
                scan_duration_seconds=5e-6,memory_unobserved_owned=[],
                subject=dict(pss_kib=begin+10,process_count=3,memory_incomplete_pids=[]),
                groups={"backend":{"pss_kib":begin},"modules":{"pss_kib":10}},
                processes=[dict(group=g,exe=f"/fixture/{exe}",Pss=pss,pid=p,start_ticks=p+300)
                           for (g,exe,pss),p in zip(mem,(pid,60,65))])

def encode(rows):
    return b"".join(json.dumps(r,separators=(",",":"),ensure_ascii=False).encode()+b"\n" for r in rows)

def fixture(temporary,mode):
    case=temporary/"case";case.mkdir()
    first,second=BACKEND
    bins={kind:dict(path=f"/fixture/{kind}",sha256=f"{i}"*64)
          for i,kind in enumerate(("binary","module","storage"),1)}
    inv=dict(binaries=bins,arguments=dict(memory_trace=mode!="disabled"))
    write(temporary/"invocation.json",inv)
    rows=[
        sample(first,999,95,0), sample(first,500,130,1), sample(first,500,195,2),
        sample(second,150,300,3), sample(second,100,304,4),
    ]
    (case/"samples.jsonl").write_bytes(encode(rows))
    events=[
        row(first,1,"begin",PHASE,100,scope=1),
        row(first,2,"sample","before_cold",125,scope=1),
        row(first,3,"sample","after_cold",185,scope=1),
        row(first,4,"end",PHASE,205,scope=1),
        row(first,5,"point","startup.http.launch.ready",208),
        row(second,1,"point","startup.http.launch.ready",290),
    ]
    if mode=="ambiguous":
        events.insert(2,row(first,6,"begin",PHASE,112,scope=1))
    if mode=="late_mark":
        events.insert(3,row(first,6,"sample","late_duplicate",185,scope=1))
    trace=encode(events)
    prefix=encode([row(21,1,"point","previous_case",9)]) if mode=="offset" else b""
    provenance=dict(validated=True,offset_bytes=len(prefix),bytes=len(trace),
                    sha256=hashlib.sha256(trace).hexdigest(),records=len(events),backends=2)
    if mode=="tamper":
        trace=trace.replace(b"before_cold",b"befare_cold")
    if mode=="truncate":
        trace=trace[:-1]
    if mode=="missing":
        prefix=trace=b""
    trace_path=temporary/"memory-trace.jsonl";trace_path.write_bytes(prefix+trace)
    ready={cycle:dict(peers=[dict(pid=pid,start_ticks=pid+300)])
           for cycle,pid in zip(("first","restart"),BACKEND)}
    phases=dict(first_launch=dict(samples=3,pss_kib=dict(peak=1009)),
                restart_launch=dict(samples=2,pss_kib=dict(peak=160)))
    report=dict(status="passed",mode="resume-idle",peers=1,repeat=0,messages_per_session=2,
                measurement=dict(status="measured",phases=phases,readiness=ready))
    if mode not in ("legacy","multi_legacy"):
        report["trace_receipt"]=provenance
    write(case/"report.json",report)
    runs=[report]+([{"other":"case"}] if mode=="multi_legacy" else [])
    write(temporary/"report.json",dict(binaries=bins,runs=runs))
    return case

def launch(leg,case):
    return subprocess.run([sys.executable,"-B",
                           str(HERE/leg/"examples/performance/history-scale/launch_peaks.py"),
                           str(case),"--trace-scopes"],capture_output=True,timeout=10)

def main():
    outcomes={
        "regular":True,"legacy":True,"offset":True,"late_mark":True,
        "tamper":False,"truncate":False,"missing":False,"ambiguous":False,
        "multi_legacy":False,"disabled":False,
    }
    size=0
    for mode,success in outcomes.items():
        with tempfile.TemporaryDirectory(prefix="trace-receipt-ab-") as t:
            case=fixture(Path(t),mode)
            b,a=(launch(leg,case) for leg in ("before","after"))
            assert (b.returncode,b.stdout,b.stderr)==(a.returncode,a.stdout,a.stderr),(mode,b,a)
            assert (b.returncode==0)==success,(mode,b.stdout,b.stderr)
            if success:
                scope,=json.loads(b.stdout)["cold_scope_alignment"]["scopes"]
                assert scope["peak"]["sequence"]==1,scope
                assert (scope["peak"]["window"] is None)==(mode=="late_mark"),scope
            print(mode,"PASS" if success else b.stderr.decode().strip())
            size+=len(b.stdout)+len(b.stderr)
    print(len(outcomes),"exact CLI pairs,",size,"stdout/stderr bytes per leg")

main()
