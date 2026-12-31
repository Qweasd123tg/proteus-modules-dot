from statistics import median
import subprocess
cases=[(0,100000),(1,30000),(2,80),(3,80)]
for mode,rounds in cases:
 p=[]
 for r in range(7):
  d={"old":[],"new":[]}
  for side in ("old","new","new","old") if r%2==0 else ("new","old","old","new"):
   vals=subprocess.check_output(["taskset","-c","6",f"./{side}-elf",str(mode),str(rounds)],text=True).strip().split()
   print(mode,r,side,*vals[2:],flush=True)
   d[side].append(tuple(map(float,vals[2:])))
  p.append(tuple(tuple(median(x[i] for x in d[s]) for i in range(4))for s in ("old","new")))
 print("summary",mode,*[round(median(x[s][i] for x in p),1)for s in (0,1)for i in range(4)],"lock_delta",round(median((x[1][0]-x[0][0])/x[0][0]*100 for x in p),2),"total_delta",round(median((x[1][2]-x[0][2])/x[0][2]*100 for x in p),2),"lock_wins",sum(x[1][0]<x[0][0] for x in p),flush=True)
