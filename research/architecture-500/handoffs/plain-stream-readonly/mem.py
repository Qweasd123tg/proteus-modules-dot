import subprocess,random,re,statistics
random.seed(312)
for kind,n in [('literal',32768),('quotes',32768),('literal',1048576),('quotes',1048576),('literal',4*1048576)]:
 ts=[]
 for _ in range(5):
  modes=['membefore','memafter'];random.shuffle(modes);v={}
  for mode in modes:
   result=subprocess.check_output(['taskset','-c','3','/tmp/plain-stream-readonly-bin',mode,kind,str(n),'1'],text=True)
   v[mode]=tuple(map(int,re.findall(r'\d+',result)))
  ts.append(v)
 print(kind,n, [tuple(statistics.median(v[m][i] for v in ts) for i in [0,1]) for m in ['membefore','memafter']],ts,flush=True)
