import random,statistics as st,subprocess,resource,json
r=random.Random(1128)
cases=[(0,1,100000,'command','mode'),(1,1,10000,'command','mode'),(8,1,1000,'command','mode'),(8,1,1000,'reference','docs'),(8,1,1000,'reference','miss'),(256,4,100,'reference','docs/sub#7-'),(1024,4,20,'command','mode'),(1024,4,20,'reference','docs/sub#7-'),(1024,4,20,'reference','miss'),(4096,16,3,'command','mode'),(4096,16,3,'reference','docs'),(4096,16,3,'reference','miss')]
def run(m,n,w,l,k,q):
 a=resource.getrusage(resource.RUSAGE_CHILDREN);v=list(map(int,subprocess.check_output(['taskset','-c','8','./fixture-opt',m,str(n),str(w),str(l),k,q]).split()));b=resource.getrusage(resource.RUSAGE_CHILDREN)
 return [v[0]/l,(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)*1e9/l,*v[1:]]
res=[]
for n,w,l,k,q in cases:
 vals=[]
 for i in range(13):
  modes=['A','AA','B'];r.shuffle(modes);vals.append({t:run('new' if t=='B' else 'old',n,w,l,k,q) for t in modes})
 print(n,w,l,k,q,'wall',*[round(st.median(x[t][0] for x in vals),2) for t in ('A','AA','B')],'CPU',*[round(st.median(x[t][1] for x in vals),2) for t in ('A','AA','B')],'wins',sum(x['B'][0]<x['A'][0] for x in vals),'HWM',*[st.median(x[t][4] for x in vals) for t in ('A','AA','B')],flush=True)
 res.append([n,w,l,k,q,vals])
open('bench-opt.json','w').write(json.dumps(res,indent=2))
