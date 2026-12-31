import subprocess
from statistics import median
cases=[("small",20,100000),("hit",4096,10000),("hit",16000,5000),("hit",16384,5000),("hit",48000,3000),("multi",48000,3000),("early",48000,3000),("tail",48000,3000),("plain",48000,2000),("plain-filled",48000,2000),("plain-filled",16000,5000),("cold",48000,5),("stream",48000,5)]
for case in cases:
 p=[]
 for r in range(7):
  d={"old":[],"new":[]}
  for side in (["old","new","new","old"] if r%2==0 else ["new","old","old","new"]):
   vals=subprocess.check_output(["taskset","-c","6",f"./{side}-elf",*map(str,case)],text=True).strip().split()
   print(*case,r,side,*vals[2:],flush=True)
   d[side].append((float(vals[2]),vals[3]))
  assert len({v[1] for val in d.values() for v in val})==1
  p.append(tuple(median(x[0] for x in d[s]) for s in ("old","new")))
 print("summary",*case,*(round(median(v[i] for v in p),1) for i in (0,1)),round(median((b-a)/a*100 for a,b in p),2),sum(b<a for a,b in p),flush=True)
