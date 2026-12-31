import subprocess,statistics as s,random
cases=[(2097152,'plain',1,20,'stable'),(2097152,'plain',4,20,'stable'),(2097152,'ansi',4,10,'stable'),(2097152,'osc',4,10,'stable'),(2097152,'ansi',4,10,'gap'),(2097152,'plain',4,20,'nohint'),(2097152,'plain',4,20,'changed'),(256,'plain',1,100000,'stable'),(256,'ansi',1,100000,'stable'),(256,'plain',1,100000,'nohint'),(4096,'plain',4,20000,'stable')]
r=random.Random(942)
for case in cases:
    a=[]; b=[]; aa=[]
    for _ in range(7):
       orders=['old','old2','new'];r.shuffle(orders)
       out={}
       for mode in orders:
          v=subprocess.check_output(['taskset','-c','8','./fixture','old' if mode=='old2' else mode,*map(str,case)],text=True)
          out[mode]=int(v)/case[3]/1000
       a.append(out['old']); aa.append(out['old2']); b.append(out['new'])
    print(case,'medus',*[round(s.median(v),3) for v in (a,aa,b)],'wins',sum(y<x for x,y in zip(a,b)), 'range', round(min(y/x for x,y in zip(a,b)),3),round(max(y/x for x,y in zip(a,b)),3),flush=True)
