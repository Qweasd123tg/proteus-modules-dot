#!/usr/bin/env python3
"""One explicit guarded Catalog phase suite, no compilation or automatic retry."""
import base64,hashlib,json,os,statistics,sys,tempfile,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
EXPECTED_PHASE="cfc720fba64a7a4164ad805f064d680a019da9dc01a42585921ff165079842cb"
with (HERE/"phase.py").open("rb")as f:assert hashlib.file_digest(f,"sha256").hexdigest()==EXPECTED_PHASE
assert not (HERE/"__pycache__").exists();sys.dont_write_bytecode=True
import phase as phase
assert Path(phase.__file__).resolve()==HERE/"phase.py"
c=phase.c
M=c.M
assert len(sys.argv)==6 and sys.argv[1]=="--explicit-benchmark-grant"
materialization_sha,resolver_sha,build_sha=sys.argv[2:5]
out=Path(sys.argv[5]).resolve()
assert out.parent==HERE and not out.exists()
os.umask(0o077)
c.no_competitors();initial=c.gate(HERE,True)
minima={k:initial[k]for k in ("workspace","tmp","mem")}
b=phase.verify_build(materialization_sha,resolver_sha,build_sha)
plan=json.loads((HERE/"bench-plan.json").read_text());plan_sha=c.sha(HERE/"bench-plan.json")
assert plan_sha==phase.PLAN_SHA
assert len(plan["scenarios"])==len(set(plan["scenarios"]))==29
assert plan["prepare_invocations"]==29 and plan["parity_invocations"]==58
assert len(plan["system_cases"])==44 and plan["system_invocations"]==44*27
assert len(plan["counting_cases"])==58 and plan["counting_invocations"]==58*2
assert plan["total_invocations"]==29+58+44*27+58*2==1391
assert plan["orders"]==[["A0","B","A1"],["B","A1","A0"],["A1","A0","B"]]
assert plan["raw_cap_bytes"]==16*M
out.mkdir(mode=0o700);fixtures=out/"fixtures";fixtures.mkdir(mode=0o700)
spool=out/"spool";spool.mkdir(mode=0o700)
c.install_signals();start=time.monotonic();deadline=start+plan["suite_seconds"]
count=0;group_stats={"cleanups":0,"signaled":0,"live_before":0,"live_after":0};sup=c.supervision()
elfs={k:(HERE/v["path"]).resolve()for k,v in b["links"].items()}
env=c.private_env(HERE)

def invoke(raw,mode,kind,scenario,variant=None,phase_name=None,repeats=None,label=None,trial=None,pos=None):
 global count
 args=[kind,scenario,str(fixtures/scenario)]
 if kind in ("timing","memory"):args+=[variant,phase_name,str(repeats)]
 argv=["/usr/bin/taskset","-c",str(b["cpu"]),str(elfs[mode]),*args]
 assert time.monotonic()<deadline
 meta={"mode":mode,"kind":kind,"scenario":scenario,"variant":variant,"phase":phase_name,
       "repeats":repeats,"label":label,"trial":trial,"position":pos,"index":count}
 record=None
 with tempfile.TemporaryFile(dir=spool)as a,tempfile.TemporaryFile(dir=spool)as z:
  try:
   record=c.controlled(argv,HERE,env,a,z,plan["process_seconds"],M,32*M if kind=="prepare"else M,minima,deadline)
   cap=M;size=os.fstat(a.fileno()).st_size;errsize=os.fstat(z.fileno()).st_size
   assert size+errsize<=cap,(size,errsize)
   a.seek(0);z.seek(0);stdout=a.read(cap);stderr=z.read(cap)
   assert len(stdout)==size and len(stderr)==errsize
   # Exact text persisted on every successful or ordinary nonzero exit;
   # malformed/over-cap output remains in the bounded failure receipt.
   text=stdout.decode("utf-8");errtext=stderr.decode("utf-8")
   q=record["cleanup"];group_stats["cleanups"]+=1;group_stats["signaled"]+=int(q["signaled"])
   group_stats["live_before"]+=len(q["live_before"]);group_stats["live_after"]+=len(q["live_after"])
   row={**meta,"receipt":record,"stdout":text,"stderr":errtext,"stdout_sha256":c.sha_bytes(stdout),"stderr_sha256":c.sha_bytes(stderr)}
   data=(json.dumps(row,separators=(",",":"))+"\n").encode()
   assert os.fstat(raw.fileno()).st_size+len(data)<=plan["raw_cap_bytes"]
   raw.write(data);raw.flush();count+=1
   assert record["exit"]==0 and record["stop"]is None and not stderr and not any(q[k]for k in ("live_before","live_after","inspection_errors","kill_errors")),record
   assert len(stdout)<=8192 and text.endswith("\n"),(size,text[:100])
   return text.rstrip("\n")
  except BaseException as e:
   if not (out/"failed-invocation.json").exists():
    c.save(out/"failed-invocation.json",{**meta,"error":repr(e)[:4096],"receipt":record,
      "stdout":sup.capture(a,M),"stderr":sup.capture(z,M),"resources":c.resources(HERE)})
   raise

def timing_summary(case,phase_name,rounds,triples):
 pairs=[];wallpairs=[];aa=[];winaa=[];valid=[];all_a=[];all_b=[]
 for t in triples:
  a=[x for x in t if x["label"]!="B"];b=[x for x in t if x["label"]=="B"][0];assert len(a)==2
  all_a+=a;all_b.append(b)
  ac=[x["cpu"]for x in a];aw=[x["wall"]for x in a]
  ratio=b["cpu"]/statistics.mean(ac);wr=b["wall"]/statistics.mean(aw)
  pairs.append(ratio);wallpairs.append(wr);aa.append(max(ac)/min(ac));winaa.append(max(aw)/min(aw))
  valid.append(all(x["cpu"]>=20_000_000 and x["wall"]>=20_000_000 and x["cpu"]<=x["wall"]*1.10+1_000_000 for x in t))
 return {"scenario":case,"phase":phase_name,"rounds":rounds,
    "old_cpu_ns":statistics.median(x["cpu"]for x in all_a)/rounds,
    "new_cpu_ns":statistics.median(x["cpu"]for x in all_b)/rounds,
    "old_wall_ns":statistics.median(x["wall"]for x in all_a)/rounds,
    "new_wall_ns":statistics.median(x["wall"]for x in all_b)/rounds,
    "cpu_ratios_all":pairs,"wall_ratios_all":wallpairs,"aa_cpu_spread":aa,"aa_wall_spread":winaa,
    "median_cpu_ratio_all":statistics.median(pairs),"median_wall_ratio":statistics.median(wallpairs),
    "cpu_wins_all":sum(x<1 for x in pairs),"wall_wins":sum(x<1 for x in wallpairs),
    "cpu_valid_pairs":valid,"cpu_valid_count":sum(valid),
    "median_cpu_ratio_valid":statistics.median([r for r,v in zip(pairs,valid)if v])if any(valid)else None,
    "cpu_valid_rule":"whole sample CPU and wall >=20ms, CPU <=1.10*wall+1ms; all three required, all wall retained"}

try:
 expected={};timing=[];memory=[]
 c.save(out/"run-plan.json",{"plan_sha256":plan_sha,"build_receipt_sha256":build_sha,"materialization_sha256":materialization_sha,
    "resolver_sha256":resolver_sha,"guard_sha256":EXPECTED_PHASE,"runner_sha256":c.sha(Path(__file__)),
    "cpu":b["cpu"],"links":b["links"],"initial":initial,"plan":plan})
 with (out/"raw.jsonl").open("xb")as raw:
  for case in plan["scenarios"]:
   q=invoke(raw,"system","prepare",case);assert q.startswith("PREPARED "+case+" ")
   x=invoke(raw,"system","parity",case);y=invoke(raw,"counting","parity",case)
   assert x==y and x.startswith("PARITY "+case+" ")
   outcome=x.split(" ",2)[2];assert outcome=="Fatal"or outcome.startswith("Valid { "),outcome
   expected[case]=outcome!="Fatal"
  for phase_name,case,repeats in plan["system_cases"]:
   triples=[]
   for trial in range(9):
    sample=[]
    for pos,label in enumerate(plan["orders"][trial%3]):
     variant="B"if label=="B"else"A"
     s=invoke(raw,"system","timing",case,variant,phase_name,repeats,label,trial,pos).split()
     assert s[:5]==["TIME",case,variant,phase_name,str(repeats)]and len(s)==8
     success,cpu,wall=map(int,s[5:]);assert success==(repeats if expected[case]else 0)and cpu>0 and wall>0
     sample.append({"label":label,"cpu":cpu,"wall":wall})
    triples.append(sample)
   timing.append(timing_summary(case,phase_name,repeats,triples))
   print("CASE_DONE",phase_name,case,flush=True)
  for phase_name,case in plan["counting_cases"]:
   results={}
   for variant in ("A","B"):
    s=invoke(raw,"counting","memory",case,variant,phase_name,1).split()
    assert s[:4]==["MEMORY",case,variant,phase_name]and len(s)==9
    ok,kept,peak,calls,requested=map(int,s[4:])
    assert ok==int(expected[case])and peak>=max(0,kept)and calls>=0 and requested>=0
    results[variant]={"kept_requested_bytes":kept,"peak_requested_bytes":peak,"allocation_or_reallocation_events":calls,
          "requested_allocation_bytes":requested}
   memory.append({"scenario":case,"phase":phase_name,"old":results["A"],"new":results["B"]})
 assert count==plan["total_invocations"]==group_stats["cleanups"] and not group_stats["live_before"]and not group_stats["live_after"]
 assert len(timing)==len(plan["system_cases"]) and len(memory)==len(plan["counting_cases"])
 assert not any(spool.iterdir()) and time.monotonic()<=deadline
 c.save(out/"timing-summary.json",timing);c.save(out/"memory.json",memory)
 assert phase.verify_build(materialization_sha,resolver_sha,build_sha)==b
 c.accumulate(minima,c.gate(HERE));assert time.monotonic()<=deadline
 files={p.name:{"bytes":p.stat().st_size,"sha256":c.sha(p)}for p in (out/"run-plan.json",out/"raw.jsonl",out/"timing-summary.json",out/"memory.json")}
 complete={"state":"COMPLETE","scope":"Actual local schema admission and optional final read; warm preflight, logical requested allocation observer, not Git/network/native Desktop/device/PSS. No acceptance decision.",
   "base":c.BASE,"product_sha256":c.PRODUCT,"materialization_sha256":materialization_sha,"resolver_sha256":resolver_sha,
   "build_sha256":build_sha,"runner_sha256":c.sha(Path(__file__)),"guard_sha256":EXPECTED_PHASE,"plan_sha256":plan_sha,
   "records":count,"timing_cases":len(timing),"counting_cases":len(memory),"parity_cases":len(expected),
   "group_cleanup":group_stats,"cpu":b["cpu"],"elf_sha256":{k:v["sha256"]for k,v in b["links"].items()},
   "minimum_resources":minima,"resources":c.resources(HERE),"elapsed_s":time.monotonic()-start,"outputs":files}
 c.save(out/"completion.json",complete)
 print("BENCH_DONE",c.sha(out/"completion.json"),files["raw.jsonl"]["sha256"])
except BaseException as e:
 if not (out/"failure.json").exists():
  c.save(out/"failure.json",{"state":"INCOMPLETE","error":repr(e)[:4096],"records":count,"group_cleanup":group_stats,
    "resources":c.resources(HERE),"minimum_resources":minima,"elapsed_s":time.monotonic()-start})
 raise
