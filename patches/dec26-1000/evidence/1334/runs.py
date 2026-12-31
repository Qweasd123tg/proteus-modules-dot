import subprocess,statistics,random,resource
r=random.Random(1223)
cases=[(8,180,'phase','draw'),(8,180,'changed','draw'),(8,100000,'steady','nodraw'),(512,12,'phase','draw'),(512,12,'changed','draw'),(2048,5,'phase','draw'),(512,12,'phase','nodraw'),(2048,5,'changed','draw')]
for lines,loops,case,draw in cases:
 rows=[]
 for i in range(7):
  order=['old','old','new'];r.shuffle(order)
  runs={'old':[],'new':[]}
  for m in order:
   before=resource.getrusage(resource.RUSAGE_CHILDREN)
   text=subprocess.check_output(['taskset','-c','8','./fixture',m,str(lines),str(loops),case,draw],text=True).split()
   after=resource.getrusage(resource.RUSAGE_CHILDREN)
   cpu=(after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)*1000/loops
   runs[m].append((int(text[0])/loops/1e6,cpu))
  rows.append((statistics.mean(v[0] for v in runs['old']),runs['new'][0][0],statistics.mean(v[1] for v in runs['old']),runs['new'][0][1],runs))
 print(lines,loops,case,draw,*(round(statistics.median(x[j] for x in rows),6) for j in range(4)),sum(x[1]<x[0] for x in rows),sum(x[3]<x[2] for x in rows),rows,flush=True)
