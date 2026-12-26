#!/usr/bin/env python3
"""Time the projection in fresh processes pinned to the same allowed CPU.
No sampling during this timing pass; bytes still compared after every execution.
BENCH_CPU can select a fixed core; default is the highest allowed CPU.
"""
from pathlib import Path
import hashlib,json,os,statistics as st,subprocess,sys
base,candidate,output=sys.argv[1:4]
n=int(sys.argv[4]) if len(sys.argv)>4 else 20
cpu=int(os.environ.get("BENCH_CPU",max(os.sched_getaffinity(0))))
results=[]
for case in ['small','big']:
 baseline=None
 for i in range(n):
  for mode,exe in ([("base",base),("candidate",candidate)] if i%2==0 else [("candidate",candidate),("base",base)]):
   args=[exe,mode,case+".jsonl","repeat-out.json"]
   s=subprocess.check_output(args,text=True,preexec_fn=lambda:os.sched_setaffinity(0,{cpu}))
   mode,rows,ms,start,end,shared,rowb=s.split()
   with open("repeat-out.json","rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
   if baseline is None:baseline=h
   assert h==baseline
   row=dict(pair=i,case=case,mode=mode,cpu=cpu,ms=float(ms),end_kib=int(end),sha256=h)
   print(json.dumps(row),flush=True);results.append(row)
 for mode in ['base','candidate']:
  arr=[r["ms"] for r in results if r["mode"]==mode and r["case"]==case]
  print(case,mode,st.median(arr),'range',min(arr),max(arr),file=sys.stderr,flush=True)
 a=[r["ms"] for r in results if r["mode"]=="base" and r["case"]==case]
 b=[r["ms"] for r in results if r["mode"]=="candidate" and r["case"]==case]
 print(case,'median paired ratio',st.median(y/x for x,y in zip(a,b)),file=sys.stderr,flush=True)
Path(output).write_text(json.dumps(results,indent=2)+'\n')
