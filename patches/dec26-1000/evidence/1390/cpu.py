import subprocess,resource,random,statistics
rng=random.Random(565);n=4000
for kind,graph in [("same","graph"),("alt","graph"),("runs","graph"),("unique","graph"),("eight","graph"),("mixed","graph"),("empty","graph"),("same","branch"),("unique","branch"),("empty","branch")]:
 samples=[]
 for i in range(7):
  order=["A1","A2","B"];rng.shuffle(order); vals={}
  for m in order:
   u=resource.getrusage(resource.RUSAGE_CHILDREN);subprocess.run(["taskset","-c","3","/tmp/git-author-identity-v3-proof-bin","benchafter" if m=="B" else "benchbefore",kind,graph,str(n)],check=True,stdout=subprocess.DEVNULL);v=resource.getrusage(resource.RUSAGE_CHILDREN);vals[m]=(v.ru_utime+v.ru_stime-u.ru_utime-u.ru_stime)*1e6/n
  samples.append(vals)
 a=statistics.median(x["A1"]for x in samples);b=statistics.median(x["B"]for x in samples);aa=statistics.median(x["A2"]/x["A1"]-1 for x in samples)*100;ab=statistics.median(x["B"]/x["A1"]-1 for x in samples)*100
 print(kind,graph,'A',round(a,3),'B',round(b,3),'AB paired%',round(ab,2),'AA paired%',round(aa,2),'wins',sum(x["B"]<x["A1"] for x in samples),'raw',samples,flush=True)
