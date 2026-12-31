#!/usr/bin/env python3
"""Same exact V2 ELF focused true-locate repeat; no build or product edit."""
import csv,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path

here=Path(__file__).resolve().parent
os.chdir(here)
assert len(sys.argv)==3 and sys.argv[1]=="--explicit-focused-repeat-grant"
dest=Path(sys.argv[2]);assert not dest.exists()
cpus=(4,6)
assert all(c in os.sched_getaffinity(0) for c in cpus)
elf=Path("fixture-system")
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
expected={
    "fixture-system":"64b3e0a9e1bb35371eb10f52ac3de71a8105133423daee73104fcf2cc2fcd6cb",
    "fixture.rs":"b50aa42a63db1eb7176fca8daaf0ecb6a69014fdc6ac80eabae0fd52ee0cfdf2",
    "disassembly.txt":"3780470dc3312852b796d80af5c78d32e88d18aa058b3013cd2d605d29e4531a",
    "run-v2-20270101/manifest.json":"c13dfd51d6b7f9fa2e18009f278ba4bf657ccf997e84009dc8fd4637568d3ab8",
    "run-v2-20270101/raw.csv":"c58ac3b58749f441737418a0ddc1650f69d00c6c5aa54051dde1f2662369a98c",
    "run-v2-20270101/same_iters_wall.csv":"3d371d3bc398da1a8a364af0232189de64861b0c761c5e35ca56ad03543c4cbb",
    "run-v2-20270101/parity.log":"da4da40b93f15ed6c78fc263b25a8342d7955e887e901dc02f933ac4eee82fd9",
}
for name,h in expected.items():assert sha(Path(name))==h
with elf.open("rb") as f:assert f.read(4)==b"\x7fELF"
prior=json.loads(Path("run-v2-20270101/manifest.json").read_text())
assert prior["status"]=="complete" and prior["rows"]==567 and prior["same_iters_wall_rows"]==27
assert prior["cpu"]==4 and prior["zero_cpu_rows"]==0
def guard(initial=False):
    assert shutil.disk_usage(here).free>=(590 if initial else 544)*1024*1024
    mem=next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
    assert mem>=(3 if initial else 1)*1024*1024
guard(True)
dest.mkdir()
def invoke(cpu,*args):
    guard()
    p=subprocess.run(["taskset","-c",str(cpu),"./fixture-system",*args],
                     check=True,text=True,capture_output=True,timeout=15)
    assert not p.stderr,p.stderr
    return p.stdout
for cpu in cpus:
    parity=invoke(cpu,"parity")
    assert len(parity.splitlines())==17 and parity.endswith("PARITY,receiver-duplicate-and-empty,ok\n")
    path=dest/f"parity-cpu{cpu}.log";path.write_text(parity)
    assert sha(path)==expected["run-v2-20270101/parity.log"]

# Predeclared, equal counts for old/new including exact former suspect.
# All actual fixture cases exist already; no new binary or synthetic method.
primary=[
 ("locate-empty","locate","empty",4000000),
 ("locate-one-none","locate","one-none",4000000),
 ("locate-one-first","locate","one-first",4000000),
 ("locate-one-missing","locate","one-missing",4000000),
 ("locate-ten-last-long","locate","ten-last",4000000),
 ("locate-ten-stale","locate","ten-stale-provider",4000000),
 ("locate-ten-last-short","locate","ten-last",1000000),
 ("selected-ten-last","selected","ten-last",4000000),
]
sanity=[
 ("locate-wide-short-last","locate","wide-short-last",1000),
 ("selected-wide-short-last","selected","wide-short-last",2000),
]
orders=[("A0","B","A1"),("B","A1","A0"),("A1","A0","B")]
units={}
def measure(cpu,op,case,variant,n):
    fields=invoke(cpu,"bench",case,op,variant,str(n)).strip().split(",")
    assert fields[:5]==["BENCH",case,op,variant,str(n)] and len(fields)==8,fields
    cpu_ns,wall_ns,value=map(int,fields[5:])
    assert cpu_ns>=0 and wall_ns>0 and value%n==0
    unit=value//n
    assert units.setdefault((op,case),unit)==unit
    return cpu_ns,wall_ns,value
def run_plan(filename,plan,trials):
    rows=zero_cpu=0
    with (dest/filename).open("x",newline="") as f:
        w=csv.writer(f);w.writerow(["case_id","operation","case","trial","case_rank","cpu","cpu_position","label_position","label","variant","iterations","cpu_ns","wall_ns","checksum"])
        for t in range(trials):
            # Rotate scenario order and alternate which CPU runs first.
            # Never run the two CPU blocks concurrently; each gets all three
            # labels in a balanced Latin square, independent of CPU order.
            for rank in range(len(plan)):
                idx=(rank+t)%len(plan)
                cid,op,case,n=plan[idx]
                cpu_order=cpus if (idx+t)%2==0 else cpus[::-1]
                for cp,cpu in enumerate(cpu_order):
                    for pos,label in enumerate(orders[t%3]):
                        variant="new" if label=="B" else "old"
                        cpu_ns,wall_ns,value=measure(cpu,op,case,variant,n)
                        rows+=1;zero_cpu+=int(cpu_ns==0)
                        w.writerow([cid,op,case,t,rank,cpu,cp,pos,label,variant,n,cpu_ns,wall_ns,value]);f.flush()
    assert rows==len(plan)*trials*len(cpus)*3
    return rows,zero_cpu
rows,zero_cpu=run_plan("raw.csv",primary,9)
sanity_rows,sanity_zero_cpu=run_plan("wide_equal_counts.csv",sanity,3)
manifest={
    "status":"complete","elf_sha256":expected["fixture-system"],"prior_manifest_sha256":expected["run-v2-20270101/manifest.json"],
    "cpus":cpus,"primary_cases":primary,"primary_trials":9,"rows":rows,"zero_cpu_rows":zero_cpu,
    "wide_cases":sanity,"wide_trials":3,"wide_rows":sanity_rows,"wide_zero_cpu_rows":sanity_zero_cpu,
    "orders":orders,"raw_sha256":sha(dest/"raw.csv"),"wide_raw_sha256":sha(dest/"wide_equal_counts.csv"),
    "parity_cpu4_sha256":sha(dest/"parity-cpu4.log"),"parity_cpu6_sha256":sha(dest/"parity-cpu6.log"),
    "scope":"Same unchanged ELF, sequential logical CPU blocks, equal counts for every arm; wall and schedstat CPU separately. Zero CPU invalid; no Android device/app/causal code-layout claim.",
}
(dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(json.dumps(manifest))
