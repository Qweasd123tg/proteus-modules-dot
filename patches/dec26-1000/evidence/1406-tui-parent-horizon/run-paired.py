import subprocess,statistics,re
from pathlib import Path
d=Path('/tmp/tui-parent-horizon')
scenarios=[(0,0,300000),(3,3,100000),(3,1,100000),(20,1,20000),(1024,1024,400),(1025,1025,400),(1200,1200,400),(4096,4096,100),(4096,0,70),(4096,1,100),(4096,2047,100),(4096,4095,100)]
for n,f,it in scenarios:
 s=subprocess.check_output(['taskset','-c','8',str(d/'bench-v2-paired'),str(n),str(f),str(it),'paired'],text=True)
 print(s,flush=True)
 vals=[]
 for i,line in enumerate(s.splitlines()):
  if i%3==0:vals.append({})
  mode=line.split()[0];vals[-1][mode]=tuple(map(float,re.search(r'wall=(\d+\.\d+) cpu=(\d+\.\d+)',line).groups()))
 for index,metric in [(0,'wall'),(1,'cpu')]:
  a=statistics.median(v['A'][index] for v in vals);aa=statistics.median(v['A2'][index] for v in vals);b=statistics.median(v['B'][index] for v in vals)
  ratios=[v['B'][index]/((v['A'][index]+v['A2'][index])/2) for v in vals if v['A'][index]+v['A2'][index]>0]
  print(f'SUM {n}/{f} {metric} a={a:.2f} b={b:.2f} a2={aa:.2f} ratio={statistics.median(ratios):.3f} wins={sum(x<1 for x in ratios)}/{len(ratios)}',flush=True)
