import random,subprocess,statistics as st,resource,json
rng=random.Random(752)
cases=[(0,'none',500000,500000),(1,'none',500000,500000),(20,'none',150000,500000),(4096,'none',3000,1000000),(8192,'none',1500,1000000),(0,'content',250000,500000),(20,'content',150000,500000),(4096,'content',3000,3000),(0,'inline',200000,200000),(20,'inline',100000,100000),(4096,'inline',1000,1000),(20,'mixed',100000,100000)]
def run(n,k,m,loops):
 a=resource.getrusage(resource.RUSAGE_CHILDREN)
 ns=int(subprocess.check_output(['taskset','-c','8','./fixture',m,str(n),k,str(loops)]))
 b=resource.getrusage(resource.RUSAGE_CHILDREN)
 return [ns/loops,(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)*1e9/loops]
res=[]
for n,k,a,b in cases:
 vals=[]
 for i in range(7):
  modes=[('A','old',a),('AA','old',a),('B','new',b)];rng.shuffle(modes)
  vals.append({t:run(n,k,m,l) for t,m,l in modes})
 print(n,k,'wall',*[round(st.median(x[t][0] for x in vals),2) for t in ('A','AA','B')],'CPU',*[round(st.median(x[t][1] for x in vals),2) for t in ('A','AA','B')],'wins',sum(x['B'][0]<x['A'][0] for x in vals),flush=True)
 res.append((n,k,a,b,vals))
open('bench.json','w').write(json.dumps(res,indent=2))
