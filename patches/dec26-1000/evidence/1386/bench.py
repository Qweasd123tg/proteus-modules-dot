import random,statistics as st,subprocess,resource,json
r=random.Random(2235);cases=[(4,100000,'mixed'),(32,10000,'mixed'),(64,5000,'mixed'),(128,1000,'mixed'),(256,200,'mixed'),(1024,30,'mixed'),(4096,5,'mixed'),(1024,30,'pending'),(1024,30,'irregular'),(256,100,'reverse'),(1024,200,'tools'),(4096,30,'tools')]
def run(m,n,l,k):
 a=resource.getrusage(resource.RUSAGE_CHILDREN);v=list(map(int,subprocess.check_output(['taskset','-c','8','./fixture',m,str(n),str(l),k]).split()));b=resource.getrusage(resource.RUSAGE_CHILDREN)
 return [v[0]/l,(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)*1e9/l,*v[1:]]
res=[]
for n,l,k in cases:
 vals=[]
 for i in range(7):
  modes=['A','AA','B'];r.shuffle(modes);vals.append({t:run('new' if t=='B' else 'old',n,l,k) for t in modes})
 print(n,l,k,'wall',*[round(st.median(x[t][0] for x in vals),2) for t in ('A','AA','B')],'CPU',*[round(st.median(x[t][1] for x in vals),2) for t in ('A','AA','B')],'wins',sum(x['B'][0]<x['A'][0] for x in vals),'HWM',*[st.median(x[t][4] for x in vals) for t in ('A','AA','B')],flush=True)
 res.append([n,l,k,vals])
open('bench.json','w').write(json.dumps(res,indent=2))
