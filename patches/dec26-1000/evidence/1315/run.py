import random,statistics,subprocess
r=random.Random(317)
for name,n in [('ordinary',3000),('text',30),('smallmeta',80),('large',2)]:
  rows=[]
  for i in range(7):
    order=['old','old','new'];r.shuffle(order);vals={'old':[],'new':[]}
    for m in order:
      o=subprocess.check_output(['taskset','-c','8','./fixture',m,name+'.json',str(n)],text=True).split()
      vals[m].append(int(o[3])/n/1e6)
    rows.append((statistics.mean(vals['old']),vals['new'][0],vals['old']))
  print(name, statistics.median(x[0] for x in rows),statistics.median(x[1] for x in rows),sum(x[1]<x[0] for x in rows),rows,flush=True)
