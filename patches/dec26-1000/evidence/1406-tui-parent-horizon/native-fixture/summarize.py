import re,statistics,sys
from pathlib import Path
p=Path(sys.argv[1]);d={}
for l in p.read_text().splitlines():
 m=re.fullmatch(r'BRANCH_AB (\S+) (\d+) (\S+) cpu=([\d.]+) wall=([\d.]+)',l)
 if m:
  name,j,mode,cpu,wall=m.groups();d.setdefault(name,{}).setdefault(int(j),{})[mode]=(float(cpu),float(wall))
for name,brackets in d.items():
 br=[v for v in brackets.values() if len(v)==3]
 if len(br)<9:continue
 for i,label in enumerate(('cpu','wall')):
  a=statistics.median(v['A'][i] for v in br);b=statistics.median(v['B'][i] for v in br);aa=statistics.median(v['A2'][i] for v in br)
  ratios=[v['B'][i]/((v['A'][i]+v['A2'][i])/2) for v in br if v['A'][i]+v['A2'][i]>0]
  controls=[v['A2'][i]/v['A'][i] for v in br if v['A'][i]>0]
  print(f'{name} {label}: A {a:.2f} B {b:.2f} A2 {aa:.2f} ratio {statistics.median(ratios):.3f} wins {sum(x<1 for x in ratios)}/{len(ratios)} A2/A {statistics.median(controls):.3f} range {min(controls):.3f}-{max(controls):.3f}')
