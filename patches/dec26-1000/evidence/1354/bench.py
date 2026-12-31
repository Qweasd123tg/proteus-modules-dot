import subprocess,statistics as s,random
cases=[(0,0,'miss',300000),(4,1,'miss',300000),(4,1,'root',300000),(4,4,'forms',300000),(32,8,'miss',50000),(256,0,'miss',50000),(1024,4,'miss',3000),(1024,1024,'miss',10),(1024,1024,'late',10),(1024,1024,'root',5000),(4096,4096,'miss',2),(4096,64,'miss',10),(64,4096,'miss',10),(1024,1024,'forms',10),(1024,1024,'global',10)]
r=random.Random(341)
for case in cases:
 a=[]; aa=[]; b=[]
 for _ in range(7):
  order=['old','old2','new'];r.shuffle(order);out={}
  for mode in order:
   out[mode]=int(subprocess.check_output(['taskset','-c','8','./fixture','old' if mode=='old2' else mode,*map(str,case)],text=True))/case[-1]/1000
  a.append(out['old']);aa.append(out['old2']);b.append(out['new'])
 print(case,'medus',*[round(s.median(v),4) for v in (a,aa,b)],'wins',sum(y<x for x,y in zip(a,b)),'range',round(min(y/x for x,y in zip(a,b)),3),round(max(y/x for x,y in zip(a,b)),3),flush=True)
