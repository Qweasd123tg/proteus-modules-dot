import subprocess,random,statistics,re
rng=random.Random(9034)
for kind,graph in [("same","graph"),("alt","graph"),("unique","graph"),("unique","branch"),("empty","branch")]:
 out=[]
 for i in range(5):
  order=["before","after"];rng.shuffle(order);vals={}
  for mode in order:
   raw=subprocess.check_output(["taskset","-c","3","/tmp/git-author-identity-v3-proof-bin",mode,kind,graph,"500"],text=True);vals[mode]=int(re.findall(r'Pss_Anon:\s+(\d+) kB',raw)[-1]);
  out.append(vals)
 a=statistics.median(v['before'] for v in out);b=statistics.median(v['after'] for v in out);print(kind,graph,a,b,'change',b-a,'raw',out,flush=True)
