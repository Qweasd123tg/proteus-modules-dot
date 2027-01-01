#!/usr/bin/env python3
"""Exclusive retired GET V1 actual decode/account phase A/A+B. No build or automatic execution."""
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
PARITY=[["tiny",0,"text",0],["tiny",0,"text",1],["tiny",0,"text",2],["tiny",0,"text",3],["scalar",0,"text",0],["scalar",0,"text",1],["scalar",0,"text",2],["scalar",0,"text",3],["file-plain",128,"text",0],["file-plain",128,"text",1],["file-plain",128,"text",2],["file-plain",128,"text",3],["file-plain",65536,"text",0],["file-plain",65536,"text",1],["file-plain",65536,"text",2],["file-plain",65536,"text",3],["file-plain",524288,"text",0],["file-plain",524288,"text",1],["file-plain",524288,"text",2],["file-plain",524288,"text",3],["file-escaped",524288,"text",0],["file-escaped",524288,"text",1],["file-escaped",524288,"text",2],["file-escaped",524288,"text",3],["file-unicode",524288,"text",0],["file-unicode",524288,"text",1],["file-unicode",524288,"text",2],["file-unicode",524288,"text",3],["listing",16,"text",0],["listing",16,"text",1],["listing",16,"text",2],["listing",16,"text",3],["listing",1000,"text",0],["listing",1000,"text",1],["listing",1000,"text",2],["listing",1000,"text",3],["duplicate",0,"text",0],["duplicate",0,"text",1],["duplicate",0,"text",2],["duplicate",0,"text",3],["malformed-early",0,"text",0],["malformed-early",0,"text",1],["malformed-early",0,"text",2],["malformed-early",0,"text",3],["malformed-late",524288,"text",0],["malformed-late",524288,"text",1],["malformed-late",524288,"text",2],["malformed-late",524288,"text",3],["trailing",65536,"text",0],["trailing",65536,"text",1],["trailing",65536,"text",2],["trailing",65536,"text",3],["deep",0,"text",0],["deep",0,"text",1],["deep",0,"text",2],["deep",0,"text",3],["bad-number",0,"text",0],["bad-number",0,"text",1],["bad-number",0,"text",2],["bad-number",0,"text",3],["random-suite",0,"text",0],["random-suite",0,"text",1],["random-suite",0,"text",2],["random-suite",0,"text",3],["tiny",0,"body",0],["tiny",0,"body",1],["tiny",0,"body",2],["tiny",0,"body",3],["file-escaped",524288,"body",0],["file-escaped",524288,"body",1],["file-escaped",524288,"body",2],["file-escaped",524288,"body",3],["listing",1000,"body",0],["listing",1000,"body",1],["listing",1000,"body",2],["listing",1000,"body",3],["lossy",0,"body",0],["lossy",0,"body",1],["lossy",0,"body",2],["lossy",0,"body",3],["strict",0,"body",0],["strict",0,"body",1],["strict",0,"body",2],["strict",0,"body",3],["limit",0,"body",0],["limit",0,"body",1],["limit",0,"body",2],["limit",0,"body",3],["limit-equal",0,"body",0],["limit-equal",0,"body",1],["limit-equal",0,"body",2],["limit-equal",0,"body",3],["malformed-late",524288,"body",0],["malformed-late",524288,"body",1],["malformed-late",524288,"body",2],["malformed-late",524288,"body",3],["random-suite",0,"body",0],["random-suite",0,"body",1],["random-suite",0,"body",2],["random-suite",0,"body",3]]
CPU=[["tiny",0,"text",0,200000],["tiny",0,"text",1,200000],["tiny",0,"text",2,200000],["tiny",0,"text",3,200000],["scalar",0,"text",0,200000],["file-plain",128,"text",0,100000],["file-plain",128,"text",1,100000],["listing",16,"text",0,5000],["listing",16,"text",1,5000],["file-plain",65536,"text",0,1500],["file-plain",65536,"text",1,1500],["file-escaped",65536,"text",0,1200],["file-escaped",65536,"text",1,1200],["file-plain",524288,"text",0,400],["file-plain",524288,"text",1,800],["file-plain",524288,"text",2,400],["file-plain",524288,"text",3,400],["file-escaped",524288,"text",0,400],["file-escaped",524288,"text",1,800],["file-escaped",524288,"text",2,400],["file-escaped",524288,"text",3,400],["file-unicode",524288,"text",0,400],["file-unicode",524288,"text",1,800],["listing",1000,"text",0,200],["listing",1000,"text",1,300],["listing",1000,"text",2,200],["listing",1000,"text",3,200],["tiny",0,"body",0,20000],["tiny",0,"body",1,20000],["file-escaped",524288,"body",0,200],["file-escaped",524288,"body",1,300],["listing",1000,"body",0,200],["listing",1000,"body",1,300],["malformed-early",0,"text",0,100000],["malformed-early",0,"text",1,100000],["malformed-late",524288,"text",0,400],["malformed-late",524288,"text",1,800],["malformed-late",524288,"text",2,400],["trailing",65536,"text",0,1200],["trailing",65536,"text",1,1200],["random",123,"text",0,20000],["random",123,"text",1,20000],["duplicate",0,"text",0,80000],["duplicate",0,"text",1,80000]]
MEMORY=[["tiny",0,"text",0],["tiny",0,"text",1],["scalar",0,"text",0],["scalar",0,"text",1],["file-plain",128,"text",0],["file-plain",128,"text",1],["file-plain",65536,"text",0],["file-plain",65536,"text",1],["file-plain",65536,"text",2],["file-plain",65536,"text",3],["file-plain",524288,"text",0],["file-plain",524288,"text",1],["file-plain",524288,"text",2],["file-plain",524288,"text",3],["file-escaped",524288,"text",0],["file-escaped",524288,"text",1],["file-escaped",524288,"text",2],["file-escaped",524288,"text",3],["file-unicode",524288,"text",0],["file-unicode",524288,"text",1],["listing",16,"text",0],["listing",16,"text",1],["listing",1000,"text",0],["listing",1000,"text",1],["listing",1000,"text",2],["listing",1000,"text",3],["duplicate",0,"text",0],["duplicate",0,"text",1],["malformed-early",0,"text",0],["malformed-early",0,"text",1],["malformed-late",524288,"text",0],["malformed-late",524288,"text",1],["trailing",65536,"text",0],["trailing",65536,"text",1],["deep",0,"text",0],["deep",0,"text",1],["bad-number",0,"text",0],["bad-number",0,"text",1],["tiny",0,"body",0],["tiny",0,"body",1],["file-escaped",524288,"body",0],["file-escaped",524288,"body",1],["file-escaped",524288,"body",2],["file-escaped",524288,"body",3],["listing",1000,"body",0],["listing",1000,"body",1],["listing",1000,"body",2],["listing",1000,"body",3],["lossy",0,"body",0],["lossy",0,"body",1],["strict",0,"body",0],["strict",0,"body",1],["malformed-late",524288,"body",0],["malformed-late",524288,"body",1]]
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
 def run(log,alloc,mode,variant,name,n,input_kind,retirement,reps,index):
  command=["taskset","-c",str(cpu),str(system if alloc=="system" else count),*( ["loopback"] if mode=="loopback" else [mode,variant,name,str(n),input_kind,str(retirement),str(reps)] )]
  check_suite();minima=resource(out)
  assert not stdout_path.exists() and not stderr_path.exists(),"previous spool not retired"
  start=time.monotonic();p=None;cleanup={}
  meta={"alloc":alloc,"mode":mode,"variant":variant,"name":name,"n":n,"input":input_kind,"retirement":retirement,"reps":reps,"index":index}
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
  a=run(log,"system","loopback","old","file-escaped",524288,"body",0,1,0)
  b=run(log,"counting","loopback","old","file-escaped",524288,"body",0,1,0)
  assert a==b
  seen=set();sources=set()
  for line in a.splitlines():
   m=re.search(r"\bretirement=(\w+)\b",line);assert m
   case=m[1];assert case in ("live","sibling","last","invalidate","unscoped") and case not in seen
   seen.add(case);sources.add(num(line,"source"));retired=case in ("last","invalidate")
   assert num(line,"old_decode")==1 and num(line,"new_decode")==int(not retired) and num(line,"account")==int(not retired) and num(line,"delivered")==int(not retired)
  assert len(seen)==5 and len(sources)==1 and next(iter(sources))>512*1024
  for name,n,input_kind,retirement in PARITY:
   a=run(log,"system","parity","old",name,n,input_kind,retirement,1,0)
   b=run(log,"counting","parity","old",name,n,input_kind,retirement,1,0)
   assert a==b and "parity " in a
   if name=="random-suite":assert num(a,"random_cases")==256;continue
   assert 0<num(a,"source")<=10*1024*1024+1
   assert all(num(a,k) in (0,1) for k in ("retired","old_decode","new_decode","account","visible"))
   if retirement==1:assert num(a,"new_decode")==0 and num(a,"account")==0 and num(a,"visible")==0
   else:assert num(a,"old_decode")==num(a,"new_decode")
  for name,n,input_kind,retirement in MEMORY:
   evidence=[]
   for v in ("old","new"):
    s=run(log,"counting","memory",v,name,n,input_kind,retirement,1,0)
    assert num(s,"after_drop")==0 and num(s,"peak")>=max(0,num(s,"live_delta"))
    assert num(s,"requests")>=0 and num(s,"requested")>=0 and num(s,"prepared")>=0
    evidence.append(tuple(num(s,k) for k in ("source","retired","successful","bytes","prepared")))
   assert evidence[0]==evidence[1],(name,input_kind,retirement,evidence)
  for name,n,input_kind,retirement,reps in CPU:
   triples=[]
   for i,order in enumerate(ORDERS):
    times={"old":[],"new":[]}
    for v in order:
     s=run(log,"system","cpu",v,name,n,input_kind,retirement,reps,i)
     assert num(s,"repeats")==reps
     c,w=num(s,"cpu"),num(s,"wall");assert c>0 and w>0
     extras=tuple(num(s,k) for k in ("source","bytes","retired","successful"))
     assert extras[2] in (0,reps) and extras[3] in (0,reps)
     times[v].append((c,w,extras))
    assert len({x[2] for a in times.values() for x in a})==1
    triples.append(times)
   a=[x for t in triples for x in t["old"]];b=[x for t in triples for x in t["new"]]
   assert len({x[2] for x in a+b})==1
   ratios=[t["new"][0][0]/statistics.mean(x[0] for x in t["old"]) for t in triples]
   wall_ratios=[t["new"][0][1]/statistics.mean(x[1] for x in t["old"]) for t in triples]
   aa=[max(x[0] for x in t["old"])/min(x[0] for x in t["old"]) for t in triples]
   summary[f"{name}:{n}:{input_kind}:{retirement}"]={"reps":reps,"source_bytes":a[0][2][0],"charged_bytes_per_invocation":a[0][2][1]/reps,"retired_per_invocation":a[0][2][2]/reps,"successful_per_invocation":a[0][2][3]/reps,"old_cpu_ns":statistics.median(x[0] for x in a)/reps,"new_cpu_ns":statistics.median(x[0] for x in b)/reps,"old_wall_ns":statistics.median(x[1] for x in a)/reps,"new_wall_ns":statistics.median(x[1] for x in b)/reps,"paired_cpu_ratios":ratios,"paired_wall_ratios":wall_ratios,"aa_cpu_spread":aa,"median_paired_cpu":statistics.median(ratios),"median_paired_wall":statistics.median(wall_ratios),"wins":sum(x<1 for x in ratios),"low_cpu_sample":min(x[0] for x in a+b)<20_000_000}
   (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
 check_suite()
 assert sha(system)==sys.argv[4] and sha(count)==sys.argv[6]
 assert guard.freeze_links(("system","counting"))==frozen
 check_suite();resource(out)
 assert not any(spool.iterdir()),"unretired private spool"
 raw=out/"results.jsonl";summ=out/"summary.json";plan=out/"plan.json"
 expected=2+2*len(PARITY)+2*len(MEMORY)+3*len(ORDERS)*len(CPU)
 with raw.open() as f:assert sum(1 for _ in f)==expected
 assert len(json.loads(summ.read_text()))==len(CPU)
 completion={"records":expected,"loopback_invocations":2,"parity_cases":len(PARITY),"memory_cases":len(MEMORY),"cpu_cases":len(CPU),"source_manifest_sha256":guard.SOURCE_MANIFEST_SHA,"guard_sha256":guard.sha(Path(guard.__file__)),"dependency_manifest_sha256":guard.sha(guard.DEP),"runner_sha256":sha(Path(__file__)),"frozen_link_files":frozen["files"],"elf_sha256":{"system":sys.argv[4],"counting":sys.argv[6]},"suite_wall_s":time.monotonic()-suite_start,"limits":caps,"outputs":{p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in (raw,summ,plan)}}
 (out/"completion.json").write_text(json.dumps(completion,sort_keys=True,indent=2)+"\n")
 print("BENCH_DONE",out,sha(raw),sha(summ),sha(out/"completion.json"))
if __name__=="__main__":
 if sys.flags.optimize:raise SystemExit("assertions required")
 ownership.install();main()
