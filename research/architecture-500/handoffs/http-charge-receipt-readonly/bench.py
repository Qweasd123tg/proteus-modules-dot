import resource,subprocess,random,statistics
random.seed(311)
for kind,n,loops,page in [('rich',200,70000,'page'),('plain',200,70000,'page'),('rich',262144,1000,'page'),('rich',1048576,200,'page'),('crlf',1048576,200,'page'),('plain',1048576,200,'page'),('plain',1048576,200,'single'),('other',1048576,40,'page'),('wide',262144,200,'page')]:
 ts=[]
 for _ in range(7):
  jobs=['A1','A2','B'];random.shuffle(jobs);v={}
  for j in jobs:
   a=resource.getrusage(resource.RUSAGE_CHILDREN)
   subprocess.run(['taskset','-c','3','/tmp/http-charge-receipt-bin','before' if j[0]=='A' else 'after',kind,str(n),str(loops),page],check=True)
   b=resource.getrusage(resource.RUSAGE_CHILDREN)
   v[j]=1e6*(b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime)/loops
  ts.append(v)
 print(kind,n,page,'A',round(statistics.median(v['A1'] for v in ts),3),'B',round(statistics.median(v['B'] for v in ts),3),'AB',round(statistics.median(100*(v['B']/v['A1']-1) for v in ts),2),'AA',round(statistics.median(100*(v['A2']/v['A1']-1) for v in ts),2),'wins',sum(v['B']<v['A1'] for v in ts),'raw',ts,flush=True)
