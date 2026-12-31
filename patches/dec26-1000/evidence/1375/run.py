from statistics import median
import subprocess
cases=[(32,0,200),(32,1,200),(64,0,200),(64,1,200),(512,0,100),(512,1,100),(4096,0,20),(4096,1,20),(10000,0,8),(10000,1,8)]
for n,esc,rounds in cases:
 pairs=[]
 for p in range(7):
  d={"old":[],"new":[]}
  for side in ("old","new","new","old") if p%2==0 else ("new","old","old","new"):
   a=subprocess.check_output(["taskset","-c","6",f"./{side}-elf",str(n),str(esc),str(rounds)],text=True).strip().split()
   print(n,esc,p,side,*a[2:],flush=True)
   d[side].append((float(a[3]),a[4]))
  assert len({h for v in d.values() for _,h in v})==1
  pairs.append(tuple(median(x[0] for x in d[s]) for s in ("old","new")))
 print("summary",n,esc,*(round(median(v[i] for v in pairs),1) for i in (0,1)),round(median((b-a)/a*100 for a,b in pairs),2),sum(b<a for a,b in pairs),flush=True)
