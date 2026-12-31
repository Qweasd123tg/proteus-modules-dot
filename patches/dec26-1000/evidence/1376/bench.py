import subprocess,random,statistics as st,resource,json
r=random.Random(431)
cases=[(0,0,'go',100000),(1,1,'go',50000),(1,1,'header',50000),(1,1,'sidebar',20000),(1,1,'catalog',20000),(1,1,'names',100000),(4096,4,'go',60),(4096,4,'header',60),(4096,4,'sidebar',40),(4096,4,'catalog',20),(4096,4,'names',2000),(4096,1,'sidebar',100)]
def run(mode,e,b,k,n):
 x=resource.getrusage(resource.RUSAGE_CHILDREN)
 v=list(map(int,subprocess.check_output(['taskset','-c','8','./fixture',mode,str(e),str(b),k,str(n)]).split()))
 y=resource.getrusage(resource.RUSAGE_CHILDREN)
 return [v[0]/n,(y.ru_utime+y.ru_stime-x.ru_utime-x.ru_stime)*1e9/n,*v[1:]]
res=[]
for e,b,k,n in cases:
 vals=[]
 for i in range(7):
  modes=['A','AA','B'];r.shuffle(modes);vals.append({t:run('new' if t=='B' else 'old',e,b,k,n) for t in modes})
 print(e,b,k,'wall',*[round(st.median(x[t][0] for x in vals),2) for t in ('A','AA','B')],'cpu',*[round(st.median(x[t][1] for x in vals),2) for t in ('A','AA','B')],'wins',sum(x['B'][0]<x['A'][0] for x in vals),'HWM',*[st.median(x[t][4] for x in vals) for t in ('A','AA','B')],flush=True)
 res.append([e,b,k,n,vals])
open('bench.json','w').write(json.dumps(res,indent=2))
