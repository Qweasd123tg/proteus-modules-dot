import random,statistics as st,subprocess,json
r=random.Random(82);L=1048576
cases=[(1,64,'ascii',100000,'empty'),(4,64,'ascii',50000,'empty'),(1,L,'ascii',50,'oldtail'),(2,L,'ascii',40,'empty'),(2,L,'ascii',40,'oldtail'),(4,L,'ascii',30,'oldtail'),(2,L//2,'unicode',30,'oldtail'),(4,L//4,'unicode',30,'oldtail'),(2,L,'emoji',30,'oldtail'),(4,L,'ansi',10,'oldtail'),(2,L,'ansi-null',10,'oldtail')]
res=[]
for n,s,k,loops,tail in cases:
 vals=[]
 for i in range(7):
  modes=['A','AA','B'];r.shuffle(modes);row={}
  for tag in modes:
   v=list(map(int,subprocess.check_output(['taskset','-c','8','./fixture','new' if tag=='B' else 'old',str(n),str(s),k,str(loops),tail]).split()))
   row[tag]=[(v[0]+v[1])/loops,v[1]/loops,v[4]]
  vals.append(row)
 print(n,s,k,tail,'TOTAL',*[round(st.median(x[t][0] for x in vals),2) for t in ('A','AA','B')],'UI',*[round(st.median(x[t][1] for x in vals),2) for t in ('A','AA','B')],'HWM',*[st.median(x[t][2] for x in vals) for t in ('A','AA','B')],flush=True)
 res.append((n,s,k,loops,tail,vals))
open('bench.json','w').write(json.dumps(res,indent=2))
