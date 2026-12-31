import subprocess,statistics as s,random,resource
cases=[(1,0,1,'first','early','flat',3000000),(1,1,1,'first','early','flat',3000000),(4,4,4,'first','early','flat',1000000),(32,16,32,'first','late','flat',50000),(128,8,5,'first','early','flat',200000),(2048,1,1,'root','late','nested',3000000),(2048,0,2048,'first','early','flat',10),(2048,8,2048,'first','late','flat',10)]
r=random.Random(645)
for case in cases:
 vals={m:[] for m in ['old','old2','new']};walls={m:[] for m in vals}
 for _ in range(7):
  order=list(vals);r.shuffle(order)
  for m in order:
   before=resource.getrusage(resource.RUSAGE_CHILDREN)
   loops=case[-1]*(100 if m=='new' and case[0]>=1024 and case[2]>=1024 else 1)
   ns=int(subprocess.check_output(['taskset','-c','8','./fixture','old' if m=='old2' else m,*map(str,case[:-1]),str(loops)],text=True))
   after=resource.getrusage(resource.RUSAGE_CHILDREN)
   us=(after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)*1e6
   vals[m].append(us/loops);walls[m].append(ns/loops/1000)
 print(case,'CPUus',*[round(s.median(vals[m]),4) for m in vals],'wallus',*[round(s.median(walls[m]),4) for m in walls],'wins',sum(y<x for x,y in zip(vals['old'],vals['new'])),'range',round(min(y/x for x,y in zip(vals['old'],vals['new'])),3),round(max(y/x for x,y in zip(vals['old'],vals['new'])),3),flush=True)
