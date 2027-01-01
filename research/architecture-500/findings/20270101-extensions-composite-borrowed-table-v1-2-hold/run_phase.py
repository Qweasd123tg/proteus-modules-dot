#!/usr/bin/env python3
"""Exclusive JSON report V1 source-linked parse/memo/root phase A/A+B. No build or automatic execution."""
import hashlib,json,os,re,signal,statistics,subprocess,sys,time,resource as pyresource
from pathlib import Path
import own_child as ownership
M=1024*1024
SPOOL_FILE_CAP=128*1024
SUCCESS_STDOUT_CAP=8192
RESULT_CAP=16*M
PROCESS_DEADLINE_SECONDS=120
SUITE_DEADLINE_SECONDS=3600
ORDERS=[("old","old","new"),("old","new","old"),("new","old","old")]*3
PARITY=[["tiny",1,0],["tiny",1,1],["empty-card",0,0],["empty-card",0,1],["card",1,0],["card",1,1],["card",64,0],["card",64,1],["card",512,0],["card",512,1],["card",1024,0],["card",1024,1],["card",4096,0],["card",4096,1],["stack",1024,0],["stack",1024,1],["escaped",1024,0],["escaped",1024,1],["escaped",4096,0],["escaped",4096,1],["unicode",1024,0],["unicode",1024,1],["unicode",4096,0],["unicode",4096,1],["two-tables",1024,0],["two-tables",1024,1],["direct",1,0],["direct",1,1],["direct",64,0],["direct",64,1],["direct",1024,0],["direct",1024,1],["direct",4096,0],["direct",4096,1],["direct-rows",1024,0],["direct-rows",1024,1],["named",1024,0],["named",1024,1],["no-table-text",512,0],["no-table-text",512,1],["no-table-text",4096,0],["no-table-text",4096,1],["no-table-many",512,0],["no-table-many",512,1],["no-table-many",1999,0],["no-table-many",1999,1],["hint-early",512,0],["hint-early",512,1],["hint-late",4096,0],["hint-late",4096,1],["nested-card",1024,0],["nested-card",1024,1],["nested-tabs",1024,0],["nested-tabs",1024,1],["tabs-root",1024,0],["tabs-root",1024,1],["late-root",1024,0],["late-root",1024,1],["late-child",1024,0],["late-child",1024,1],["direct-late-type",1024,0],["direct-late-type",1024,1],["threshold-equal",64,0],["threshold-equal",64,1],["threshold-plus",64,0],["threshold-plus",64,1],["cap-equal",1024,0],["cap-equal",1024,1],["cap-plus",1024,0],["cap-plus",1024,1],["duplicate-root",1024,0],["duplicate-root",1024,1],["duplicate-table",1024,0],["duplicate-table",1024,1],["duplicate-sibling",1024,0],["duplicate-sibling",1024,1],["ragged-late",1024,0],["ragged-late",1024,1],["bad-filter",1024,0],["bad-filter",1024,1],["bad-sibling",1024,0],["bad-sibling",1024,1],["nonobject",1024,0],["nonobject",1024,1],["trailing",1024,0],["trailing",1024,1],["truncated",1024,0],["truncated",1024,1],["depth24",512,0],["depth24",512,1],["depth25",512,0],["depth25",512,1],["nodes2000",512,0],["nodes2000",512,1],["nodes2001",512,0],["nodes2001",512,1],["direct-ragged",1024,0],["direct-ragged",1024,1]]
CPU=[["cpu-cold","card",512,1,450],["cpu-cold","card",1024,0,300],["cpu-cold","card",1024,1,300],["cpu-cold","card",4096,1,100],["cpu-cold","stack",1024,1,300],["cpu-cold","escaped",1024,0,300],["cpu-cold","escaped",4096,1,100],["cpu-cold","unicode",1024,1,300],["cpu-cold","unicode",4096,0,100],["cpu-cold","two-tables",1024,1,150],["cpu-cold","tiny",1,0,40000],["cpu-cold","empty-card",0,0,40000],["cpu-cold","card",1,1,15000],["cpu-cold","card",64,1,2000],["cpu-cold","direct",1,1,20000],["cpu-cold","direct",64,1,2000],["cpu-cold","direct",1024,1,400],["cpu-cold","direct",4096,0,150],["cpu-cold","direct-rows",1024,1,400],["cpu-cold","named",1024,1,400],["cpu-cold","no-table-text",512,1,2000],["cpu-cold","no-table-text",4096,1,400],["cpu-cold","no-table-many",512,1,300],["cpu-cold","no-table-many",1999,1,80],["cpu-cold","hint-early",512,1,2000],["cpu-cold","hint-early",4096,1,400],["cpu-cold","hint-late",512,1,2000],["cpu-cold","hint-late",4096,1,400],["cpu-cold","nested-card",1024,1,250],["cpu-cold","nested-tabs",1024,1,250],["cpu-cold","tabs-root",1024,1,250],["cpu-cold","late-root",1024,1,250],["cpu-cold","late-child",1024,1,250],["cpu-cold","direct-late-type",1024,1,250],["cpu-cold","threshold-equal",64,1,2000],["cpu-cold","threshold-plus",64,1,2000],["cpu-cold","duplicate-root",1024,1,250],["cpu-cold","duplicate-table",1024,1,250],["cpu-cold","ragged-late",1024,1,200],["cpu-cold","bad-sibling",1024,1,250],["cpu-cold","trailing",1024,1,250],["cpu-warm","tiny",1,0,40000],["cpu-warm","card",64,1,5000],["cpu-warm","direct",64,1,5000]]
MEMORY=[["memory","tiny",1,1],["memory","empty-card",0,1],["memory","card",1,1],["memory","card",64,1],["memory","card",512,1],["memory","card",1024,1],["memory","card",4096,1],["memory","stack",1024,1],["memory","escaped",1024,1],["memory","escaped",4096,1],["memory","unicode",1024,1],["memory","unicode",4096,1],["memory","two-tables",1024,1],["memory","direct",1,1],["memory","direct",64,1],["memory","direct",1024,1],["memory","direct",4096,1],["memory","direct-rows",1024,1],["memory","named",1024,1],["memory","no-table-text",512,1],["memory","no-table-text",4096,1],["memory","no-table-many",512,1],["memory","no-table-many",1999,1],["memory","hint-early",512,1],["memory","hint-late",4096,1],["memory","nested-card",1024,1],["memory","nested-tabs",1024,1],["memory","tabs-root",1024,1],["memory","late-root",1024,1],["memory","late-child",1024,1],["memory","direct-late-type",1024,1],["memory","threshold-equal",64,1],["memory","threshold-plus",64,1],["memory","cap-equal",1024,1],["memory","cap-plus",1024,1],["memory","duplicate-root",1024,1],["memory","duplicate-table",1024,1],["memory","duplicate-sibling",1024,1],["memory","ragged-late",1024,1],["memory","bad-filter",1024,1],["memory","bad-sibling",1024,1],["memory","nonobject",1024,1],["memory","trailing",1024,1],["memory","truncated",1024,1],["memory","depth24",512,1],["memory","depth25",512,1],["memory","nodes2000",512,1],["memory","nodes2001",512,1],["memory","direct-ragged",1024,1],["memory","card",4096,0],["memory","escaped",4096,0],["memory","direct",4096,0],["memory-warm","tiny",1,0],["memory-warm","card",64,1],["memory-warm","direct",64,1],["memory-replace","card",4096,1],["memory-replace","escaped",4096,1],["memory-replace","hint-late",4096,1],["memory-replace","no-table-text",4096,1],["memory-replace","nested-tabs",1024,1],["memory-replace","bad-sibling",1024,1]]
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(M),b""):h.update(b)
 return h.hexdigest()
def resource(p,initial=False):
 v=os.statvfs(p);w=v.f_bavail*v.f_frsize
 t=os.statvfs("/tmp");tmp=t.f_bavail*t.f_frsize
 import guarded_link as guard
 mem=guard.available()
 assert w>=(8 if initial else 2)*1024*M and tmp>=(512 if initial else 128)*M and mem>=(4 if initial else 1.5)*1024*1024,(w,tmp,mem)
 return [w,tmp,mem]
def cap_child_spool():
 # Each child writes only the two redirected regular log files. Kernel
 # limit is per file, so even a failing assertion cannot flood the pipe
 # buffer/memory or the disk between parent polling ticks.
 _,hard=pyresource.getrlimit(pyresource.RLIMIT_FSIZE)
 cap=SPOOL_FILE_CAP if hard==pyresource.RLIM_INFINITY else min(hard,SPOOL_FILE_CAP)
 pyresource.setrlimit(pyresource.RLIMIT_FSIZE,(cap,cap))
def num(s,k):
 m=re.search(r"(?:^|\s)"+re.escape(k)+r"=(-?\d+)(?=\s|$)",s)
 assert m,(k,s)
 return int(m.group(1))
def main():
 if len(sys.argv)!=8 or sys.argv[1]!="--explicit-benchmark-grant":
  raise SystemExit("requires --explicit-benchmark-grant CPU SYSTEM_ELF SYSTEM_SHA COUNT_ELF COUNT_SHA OUTPUT")
 os.umask(0o077)
 suite_start=time.monotonic();suite_deadline=suite_start+SUITE_DEADLINE_SECONDS
 def check_suite():
  assert time.monotonic()<suite_deadline,"suite deadline"
 cpu=int(sys.argv[2]);assert cpu in os.sched_getaffinity(0)
 out=Path(sys.argv[7]).resolve();assert not out.exists()
 resource(out.parent,True);check_suite()
 system,count=Path(sys.argv[3]).resolve(),Path(sys.argv[5]).resolve()
 for path,h in [(system,sys.argv[4]),(count,sys.argv[6])]:
  assert path.is_file() and os.access(path,os.X_OK) and sha(path)==h
  with path.open("rb") as f:assert f.read(4)==b"\x7fELF"
 assert system!=count and sys.argv[4]!=sys.argv[6]
 import guarded_link as guard
 frozen=guard.freeze_links(("system","counting"));receipts=frozen["receipts"]
 for mode,elf,h in [("system",system,sys.argv[4]),("counting",count,sys.argv[6])]:
  rec=receipts[mode]
  assert Path(rec["elf"]).resolve()==elf and rec["elf_sha256"]==h and rec["cpu"]==cpu
 check_suite();resource(out.parent,True);out.mkdir(mode=0o700)
 spool=out/"spool";spool.mkdir(mode=0o700)
 stdout_path=spool/"stdout";stderr_path=spool/"stderr"
 caps={"spool_file_bytes":SPOOL_FILE_CAP,"successful_stdout_bytes":SUCCESS_STDOUT_CAP,"results_bytes":RESULT_CAP,"process_seconds":PROCESS_DEADLINE_SECONDS,"suite_seconds":SUITE_DEADLINE_SECONDS}
 (out/"plan.json").write_text(json.dumps({"cpu":cpu,"elf":{"system":{"bytes":system.stat().st_size,"sha256":sys.argv[4]},"counting":{"bytes":count.stat().st_size,"sha256":sys.argv[6]}},"product_sha256":guard.PRODUCT,"source_manifest_sha256":guard.SOURCE_MANIFEST_SHA,"guard_sha256":guard.sha(Path(guard.__file__)),"dependency_manifest_sha256":guard.sha(guard.DEP),"receipts":receipts,"frozen_link_files":frozen["files"],"parity":PARITY,"cpu_cases":CPU,"memory":MEMORY,"orders":ORDERS,"limits":caps},indent=2)+"\n")
 def run(log,alloc,mode,variant,name,n,filters,reps,index):
  command=["taskset","-c",str(cpu),str(system if alloc=="system" else count),mode,variant,name,str(n),str(filters),str(reps)]
  check_suite();minima=resource(out)
  assert not stdout_path.exists() and not stderr_path.exists(),"previous spool not retired"
  start=time.monotonic();p=None;cleanup={}
  meta={"alloc":alloc,"mode":mode,"variant":variant,"name":name,"n":n,"filters":filters,"reps":reps,"index":index}
  def tick():
   check_suite()
   q=resource(out)
   minima[:]=[min(a,b) for a,b in zip(minima,q)]
   assert time.monotonic()-start<PROCESS_DEADLINE_SECONDS,"process deadline"
   assert stdout_path.stat().st_size<=SPOOL_FILE_CAP and stderr_path.stat().st_size<=SPOOL_FILE_CAP,"spool cap"
   return q
  try:
   with stdout_path.open("xb") as f,stderr_path.open("xb") as e:
    with ownership.owned(command,cleanup=cleanup,stdout=f,stderr=e,preexec_fn=cap_child_spool) as (p,cleanup):
     while True:
      ownership.pending();tick()
      if ownership.leader_exited(p):break
      time.sleep(.05)
    q=tick()
   elapsed=time.monotonic()-start
   stdout_bytes=stdout_path.read_bytes();stderr_bytes=stderr_path.read_bytes()
   stdout=stdout_bytes.decode("utf-8");stderr=stderr_bytes.decode("utf-8")
   rec={**meta,"stdout":stdout,"stderr":stderr,"exit":p.returncode,"cleanup":cleanup,"resource":q,"resource_minimum":minima,"guard_observed_wall_s":elapsed,"stdout_sha256":sha(stdout_path),"stderr_sha256":sha(stderr_path)}
   raw=(json.dumps(rec,separators=(",",":"))+"\n").encode()
   assert os.fstat(log.fileno()).st_size+len(raw)<=RESULT_CAP,"results cap"
   log.write(raw.decode());log.flush()
   assert p.returncode==0 and not stderr_bytes and len(stdout_bytes)<SUCCESS_STDOUT_CAP,(p.returncode,len(stdout_bytes),len(stderr_bytes))
   # Retire only this invocation's private spool after exact output has
   # been committed to the raw result. On failure keep the capped files.
   stdout_path.unlink();stderr_path.unlink()
   return stdout
  except BaseException as failure:
   failure_receipt={**meta,"error":repr(failure)[:4096],"exit":cleanup.get("leader_rc") if p is None else p.returncode,"cleanup":cleanup,"guard_observed_wall_s":time.monotonic()-start,"resource_minimum":minima,"spool":{x.name:{"bytes":x.stat().st_size,"sha256":sha(x)} for x in (stdout_path,stderr_path) if x.is_file()}}
   with (out/"failure.json").open("x") as f:f.write(json.dumps(failure_receipt,indent=2)+"\n")
   raise
 summary={}
 with (out/"results.jsonl").open("x") as log:
  for name,n,filters in PARITY:
   a=run(log,"system","parity","old",name,n,filters,1,0)
   b=run(log,"counting","parity","old",name,n,filters,1,0)
   assert a==b and "parity " in a
   assert num(a,"source")<=256*1024+(name=="cap-plus")
   assert num(a,"valid") in (0,1) and num(a,"bytes")>0
   assert all(num(a,k) in (0,1) for k in ("memo","direct","composite"))
  for mode,name,n,filters in MEMORY:
   evidence=[]
   for v in ("old","new"):
    s=run(log,"counting",mode,v,name,n,filters,1,0)
    assert num(s,"dropped")==0 and num(s,"peak")>=max(0,num(s,"live_delta"))
    assert num(s,"requests")>=0 and num(s,"initial_memo")>=0
    if mode=="memory":assert num(s,"initial_memo")==0
    else:assert num(s,"initial_memo")>0
    evidence.append(tuple(num(s,k) for k in ("source","bytes","valid","memo")))
   assert evidence[0]==evidence[1],(mode,name,evidence)
  for mode,name,n,filters,reps in CPU:
   triples=[]
   for i,order in enumerate(ORDERS):
    times={"old":[],"new":[]}
    for v in order:
     s=run(log,"system",mode,v,name,n,filters,reps,i)
     assert num(s,"repeats")==reps
     c,w=num(s,"cpu"),num(s,"wall");assert c>0 and w>0
     extras=tuple(num(s,k) for k in ("source","bytes","errors","memo"))
     assert extras[2] in (0,reps)
     times[v].append((c,w,extras))
    assert len({x[2] for a in times.values() for x in a})==1
    triples.append(times)
   a=[x for t in triples for x in t["old"]];b=[x for t in triples for x in t["new"]]
   assert len({x[2] for x in a+b})==1
   ratios=[t["new"][0][0]/statistics.mean(x[0] for x in t["old"]) for t in triples]
   wall_ratios=[t["new"][0][1]/statistics.mean(x[1] for x in t["old"]) for t in triples]
   aa=[max(x[0] for x in t["old"])/min(x[0] for x in t["old"]) for t in triples]
   summary[f"{mode}:{name}:{n}:{filters}"]={"reps":reps,"source_bytes":a[0][2][0],"root_lf_bytes_per_render":a[0][2][1]/reps,"errors_per_render":a[0][2][2]/reps,"old_cpu_ns":statistics.median(x[0] for x in a)/reps,"new_cpu_ns":statistics.median(x[0] for x in b)/reps,"old_wall_ns":statistics.median(x[1] for x in a)/reps,"new_wall_ns":statistics.median(x[1] for x in b)/reps,"paired_cpu_ratios":ratios,"paired_wall_ratios":wall_ratios,"aa_cpu_spread":aa,"median_paired_cpu":statistics.median(ratios),"median_paired_wall":statistics.median(wall_ratios),"wins":sum(x<1 for x in ratios),"low_cpu_sample":min(x[0] for x in a+b)<20_000_000}
   (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
 check_suite()
 assert sha(system)==sys.argv[4] and sha(count)==sys.argv[6]
 assert guard.freeze_links(("system","counting"))==frozen
 check_suite();resource(out)
 assert not any(spool.iterdir()),"unretired private spool"
 raw=out/"results.jsonl";summ=out/"summary.json";plan=out/"plan.json"
 expected=2*len(PARITY)+2*len(MEMORY)+3*len(ORDERS)*len(CPU)
 with raw.open() as f:assert sum(1 for _ in f)==expected
 assert len(json.loads(summ.read_text()))==len(CPU)
 completion={"records":expected,"parity_cases":len(PARITY),"memory_cases":len(MEMORY),"cpu_cases":len(CPU),"source_manifest_sha256":guard.SOURCE_MANIFEST_SHA,"guard_sha256":guard.sha(Path(guard.__file__)),"dependency_manifest_sha256":guard.sha(guard.DEP),"runner_sha256":sha(Path(__file__)),"frozen_link_files":frozen["files"],"elf_sha256":{"system":sys.argv[4],"counting":sys.argv[6]},"suite_wall_s":time.monotonic()-suite_start,"limits":caps,"outputs":{p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in (raw,summ,plan)}}
 (out/"completion.json").write_text(json.dumps(completion,sort_keys=True,indent=2)+"\n")
 print("BENCH_DONE",out,sha(raw),sha(summ),sha(out/"completion.json"))
if __name__=="__main__":
 assert not sys.flags.optimize
 ownership.install();main()
