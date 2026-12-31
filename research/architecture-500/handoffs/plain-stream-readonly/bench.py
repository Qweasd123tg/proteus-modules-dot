import resource,subprocess,random,statistics
random.seed(312)
for kind,n,loops in [('literal',200,80000),('literal',8192,5000),('links',8192,50),('literal',16384,1500),('literal',32768,900),('unicode',32768,700),('quotes',32768,150),('dense',32768,200),('controls',32768,200),('links',32768,15),('literal',1048576,35),('quotes',1048576,5)]:
 ts=[]
 for _ in range(7):
  jobs=['A1','A2','B'];random.shuffle(jobs);v={}
  for j in jobs:
   a=resource.getrusage(resource.RUSAGE_CHILDREN)
   subprocess.run(['taskset','-c','3','/tmp/plain-stream-readonly-bin','before' if j[0]=='A' else 'after',kind,str(n),str(loops)],check=True)
   b=resource.getrusage(resource.RUSAGE_CHILDREN)
   v[j]=1e6*(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)/loops
  ts.append(v)
 print(kind,n,'A',round(statistics.median(v['A1'] for v in ts),3),'B',round(statistics.median(v['B'] for v in ts),3),'AB',round(statistics.median(100*(v['B']/v['A1']-1) for v in ts),2),'AA',round(statistics.median(100*(v['A2']/v['A1']-1) for v in ts),2),'wins',sum(v['B']<v['A1'] for v in ts),'raw',ts,flush=True)
