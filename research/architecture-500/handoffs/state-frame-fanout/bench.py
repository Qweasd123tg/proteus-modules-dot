import resource,subprocess,random,statistics
random.seed(310)
for n,k,loops in [(0,1,18000),(10,1,7000),(100,1,1500),(10,2,4000),(100,2,500),(100,7,100),(512,7,20),(2048,7,8)]:
 triples=[]
 for _ in range(7):
  jobs=['A1','A2','B']; random.shuffle(jobs); vals={}
  for job in jobs:
   a=resource.getrusage(resource.RUSAGE_CHILDREN)
   subprocess.run(['taskset','-c','3','/tmp/state-fanout-bin','before' if job[0]=='A' else 'after',str(n),str(k),str(loops)],check=True)
   b=resource.getrusage(resource.RUSAGE_CHILDREN)
   vals[job]=1e6*(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)/loops
  triples.append(vals)
 aa=statistics.median([100*(v['A2']/v['A1']-1) for v in triples]); ab=statistics.median([100*(v['B']/v['A1']-1) for v in triples])
 print(n,k,'A',round(statistics.median(v['A1'] for v in triples),3),'B',round(statistics.median(v['B'] for v in triples),3),'pair AB',round(ab,2),'AA',round(aa,2),'wins',sum(v['B']<v['A1'] for v in triples),'raw',triples,flush=True)
