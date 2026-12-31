import subprocess,random,statistics as st
rng=random.Random(1403)
for prior,n,hint,stride,loops in [(4,10,'yes',1,30000),(60,10,'yes',1,10000),(399,10,'yes',1,2000),(60,1000,'yes',1,1200),(60,4096,'yes',1,500),(60,1000,'no',1,1200),(60,1000,'yes',2,1200)]:
 vals=[]
 for i in range(7):
  order=['A','B','A2'];rng.shuffle(order);row={}
  for tag in order:
   v=subprocess.check_output(['taskset','-c','8','./bench',str(prior),str(n),'new' if tag=='B' else 'old',hint,str(stride),str(loops)],text=True).split()
   row[tag]=tuple(map(int,v[-3:]))
  assert row['A'][2]==row['B'][2]==row['A2'][2]
  assert row['B'][1]==(0 if hint=='yes' and stride==1 else loops)
  vals.append(row)
  print('raw',prior,n,hint,stride,loops,i,row,flush=True)
 a=[v['A'][0]/loops for v in vals];b=[v['B'][0]/loops for v in vals];a2=[v['A2'][0]/loops for v in vals]
 print('summary',prior,n,hint,stride,loops,[st.median(z) for z in [a,b,a2]],st.median(y/((x+z)/2)for x,y,z in zip(a,b,a2)),flush=True)
