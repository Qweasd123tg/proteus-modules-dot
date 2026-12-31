import random,statistics as st,subprocess,resource,json
r=random.Random(670)
cases=[(128,100000,'same'),(128,100000,'last'),(65536,10000,'same'),(65536,10000,'last'),(1048576,200,'same'),(1048576,200,'last'),(1048576,200,'first'),(1048576,200,'metadata'),(4194304,50,'same'),(4194304,50,'last'),(4194304,50,'first'),(4194304,1,'same'),(4194304,1,'last')]
def run(m,s,l,k):
 a=resource.getrusage(resource.RUSAGE_CHILDREN);v=list(map(int,subprocess.check_output(['taskset','-c','8','./fixture-admit',m,str(s),str(l),k]).split()));b=resource.getrusage(resource.RUSAGE_CHILDREN)
 return [v[0]/l,(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)*1e9/l,*v[1:]]
res=[]
for s,l,k in cases:
 vals=[]
 for i in range(11):
  modes=['A','AA','B'];r.shuffle(modes);vals.append({t:run('new' if t=='B' else 'old',s,l,k) for t in modes})
 print(s,l,k,'wall',*[round(st.median(x[t][0] for x in vals),2) for t in ('A','AA','B')],'CPU',*[round(st.median(x[t][1] for x in vals),2) for t in ('A','AA','B')],'wins',sum(x['B'][0]<x['A'][0] for x in vals),'HWM',*[st.median(x[t][4] for x in vals) for t in ('A','AA','B')],flush=True)
 res.append([s,l,k,vals])
open('bench-admit.json','w').write(json.dumps(res,indent=2))
