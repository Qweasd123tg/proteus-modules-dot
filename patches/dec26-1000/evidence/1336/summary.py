import statistics as s,collections
from pathlib import Path
for log in ["ab.log","aa.log"]:
 p=Path(__file__).with_name(log)
 if not p.exists():continue
 print(log)
 d=collections.defaultdict(lambda:[collections.defaultdict(list),collections.defaultdict(list)])
 for l in p.open():
  i,v,n,w,c,k=l.split();d[n][int(v)][int(i)].append((float(w),float(c),k))
 for n,(a,b) in d.items():
  A=[z for v in a.values() for z in v];B=[z for v in b.values() for z in v]
  if not A or not B:continue
  assert len({z[2] for z in A+B})==1
  x=s.median(v[0] for v in A);y=s.median(v[0] for v in B)
  pairs=[(s.median(z[0] for z in a[i]),s.median(z[0] for z in b[i])) for i in sorted(a.keys()&b.keys()) if len(a[i])==len(b[i])==2]
  r=s.median((v/u-1)*100 for u,v in pairs) if pairs else 0
  print(f"{n:24} {x:12.3f} -> {y:11.3f} ns, {x/y:9.2f}x, paired {r:+7.2f}%, {sum(v<u for u,v in pairs)}/{len(pairs)}, cpu {s.median(v[1] for v in A):.3f}->{s.median(v[1] for v in B):.3f}, N={len(A)}/{len(B)}")
