#!/usr/bin/env python3
"""No compiler. Run only after root grant, non-DCE linked proof and parity."""
import csv,hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
assert len(sys.argv)==5 and sys.argv[1]=="--explicit-measurement-grant"
cpu=int(sys.argv[2]); expected_elf=sys.argv[3]; dest=Path(sys.argv[4])
assert cpu in os.sched_getaffinity(0)
assert not dest.exists()
elf=Path("fixture-system")
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
assert sha(elf)==expected_elf
assert sha(Path("fixture.rs"))=="b50aa42a63db1eb7176fca8daaf0ecb6a69014fdc6ac80eabae0fd52ee0cfdf2"
with elf.open("rb") as f: assert f.read(4)==b"\x7fELF"
assert Path("disassembly.txt").stat().st_size>0
def guard(initial=False):
    assert shutil.disk_usage(here).free>=(590 if initial else 544)*1024*1024
    mem=next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
    assert mem>=(3 if initial else 1)*1024*1024
guard(True)
dest.mkdir()
def invoke(*args):
    guard()
    p=subprocess.run(["taskset","-c",str(cpu),"./fixture-system",*args],
                     check=True,text=True,capture_output=True,timeout=15)
    assert not p.stderr,p.stderr
    return p.stdout
parity=invoke("parity")
assert len(parity.splitlines())==17 and parity.endswith("PARITY,receiver-duplicate-and-empty,ok\n")
(dest/"parity.log").write_text(parity)
# A/B have intentionally different iterations only for the wide selected
# projection (old can scan the whole catalog, new has constant work).
# Divide each raw interval and validated checksum by that row's iterations.
# Keep A0/A1 identical and all true locate controls identical.
selected_cases=[
 ("empty",4000000,4000000),("one-none",4000000,4000000),
 ("one-first",4000000,4000000),("one-missing",4000000,4000000),
 ("ten-last",4000000,4000000),("ten-stale-provider",4000000,4000000),
 ("many-providers",500000,500000),
 ("wide-short-first",4000000,4000000),("wide-short-last",1000,8000000),
 ("wide160-none",4000000,4000000),("wide160-last",1000,8000000),
 ("wide160-missing",1000,8000000),("wide240-first",4000000,4000000),
 ("wide240-last",1000,8000000),("wide240-missing",1000,8000000),
 ("wide640-last",1000,8000000)]
locate_controls=[
 ("empty",4000000,4000000),("one-none",4000000,4000000),
 ("ten-last",4000000,4000000),("wide-short-last",1000,1000),
 ("wide240-last",1000,1000)]
plan=[("selected",c,a,b) for c,a,b in selected_cases]+[("locate",c,a,b) for c,a,b in locate_controls]
orders=[("A0","B","A1"),("B","A1","A0"),("A1","A0","B")]
checksum={}
def measure(op,c,variant,n):
    fields=invoke("bench",c,op,variant,str(n)).strip().split(",")
    assert fields[:5]==["BENCH",c,op,variant,str(n)] and len(fields)==8,fields
    cpu_ns,wall_ns,value=map(int,fields[5:])
    assert cpu_ns>=0 and wall_ns>0
    # Fixture independently checks its exact expected folded sum.
    # Every fixed legal fixture checksum fits in 64-bit for these
    # iteration counts; validate normalized parity across both plans too.
    assert value % n == 0
    unit=value//n
    prior=checksum.setdefault((op,c),unit);assert prior==unit
    return cpu_ns,wall_ns,value
def run_plan(filename,cases,trials):
    rows=zero_cpu=0
    with (dest/filename).open("x",newline="") as f:
        w=csv.writer(f);w.writerow(["operation","case","trial","position","label","variant","iterations","cpu_ns","wall_ns","checksum"])
        for op,c,old_n,new_n in cases:
            for trial in range(trials):
                for pos,label in enumerate(orders[trial%3]):
                    variant="new" if label=="B" else "old"
                    n=new_n if variant=="new" else old_n
                    cpu_ns,wall_ns,value=measure(op,c,variant,n)
                    rows+=1
                    zero_cpu+=int(cpu_ns==0)
                    w.writerow([op,c,trial,pos,label,variant,n,cpu_ns,wall_ns,value]);f.flush()
    assert rows==len(cases)*trials*3
    return rows,zero_cpu
row_count,zero_cpu_rows=run_plan("raw.csv",plan,9)
# Same-iteration corroboration for the three representative wide scans.
# Three balanced triplets per case, both 2000 calls. Short B may have
# unaccounted schedstat CPU; use this file for wall direction only, not
# precise single-digit nanosecond or CPU claims. Primary rows use longer B.
sanity=[("selected",c,2000,2000) for c in
        ("wide-short-last","wide240-last","wide640-last")]
sanity_rows,sanity_zero_cpu=run_plan("same_iters_wall.csv",sanity,3)
manifest={"status":"complete","elf_sha256":expected_elf,"cpu":cpu,
          "fixture_sha256":sha(Path("fixture.rs")),"disassembly_sha256":sha(Path("disassembly.txt")),
          "parity_sha256":sha(dest/"parity.log"),"raw_sha256":sha(dest/"raw.csv"),
          "cases":plan,"rows":row_count,"zero_cpu_rows":zero_cpu_rows,
          "same_iters_wall_sha256":sha(dest/"same_iters_wall.csv"),
          "same_iters_wall_cases":sanity,"same_iters_wall_rows":sanity_rows,
          "same_iters_wall_zero_cpu_rows":sanity_zero_cpu,
          "scope":"same-image Linux host direct method phase; normalize actual iterations per row, compare wall and CPU separately; zero schedstat samples invalid for CPU inference; same-iteration wide wall corroboration only; no Android/device/full-app claim"}
(dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(json.dumps(manifest))
