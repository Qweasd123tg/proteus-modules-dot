import subprocess
from pathlib import Path
d=Path(__file__).parent
modes="tiny-first tiny-last normal-contig-mid normal-scatter-last wide-contig-first wide-contig-mid wide-contig-last wide-scatter-last wide-filter-last many-project-last".split()
for aa in (False,True):
 with (d/("aa.log" if aa else "ab.log")).open('w',buffering=1) as f:
  for name in modes:
   if aa and name.startswith("wide") and name not in ("wide-contig-first","wide-filter-last"):continue
   for i in range(7):
    for v in ([0,1,1,0] if i%2==0 else [1,0,0,1]):
     bin=d/("new-bench" if v and not aa else "old-bench")
     result=subprocess.check_output(["taskset","-c","6",str(bin),name],text=True).strip()
     print(i,v,result,file=f)
