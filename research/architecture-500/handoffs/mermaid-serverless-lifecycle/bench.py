import subprocess,json,os,time,statistics,hashlib,random
from pathlib import Path
root=Path(__file__).resolve().parent.parent/'restored/Proteus-desktop-extensions/packages/mermaid-render'
theme={"foreground":"#909090","background":"#202020","muted":"#707070","border":"#454545","accent":"#aa7788","danger":"#aa3333","surface":"#222222","surface_alt":"#292929","font_family":"sans-serif","font_family_mono":"monospace"}
def start():
 return subprocess.Popen(['taskset','-c','3','node','--max-old-space-size=96','--no-addons','worker.mjs','--raw-svg-v1'],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
def stop(p):
 p.kill();p.wait();p.stdin.close();p.stdout.close();p.stderr.close()
def pss(p):
 try:
  d={}
  for line in Path(f'/proc/{p.pid}/smaps_rollup').read_text().splitlines():
   if line.startswith(('Pss:','Pss_Anon:','Rss:')): k,v,*_=line.split();d[k[:-1]]=int(v)
  return d
 except FileNotFoundError: return {}
def run_job(p,s):
 p.stdin.write((json.dumps({"source":s,"theme":theme},ensure_ascii=False,separators=(',',':'))+'\n').encode());p.stdin.flush()
 head=p.stdout.readline();assert head,(p.poll(),p.stderr.read())
 d=json.loads(head);assert d.get("ok"),d
 if d.get("svg_encoding")=="raw-utf8-v1":
  n=d["svg_bytes"];raw=p.stdout.read(n);assert len(raw)==n and p.stdout.read(1)==b'\n';svg=raw.decode()
 else:svg=d["svg"]
 assert svg.startswith("<svg")
 return hashlib.sha256(svg.encode()).hexdigest(),len(svg.encode()),d['width'],d['height']
def work(n,edges):
 return ['flowchart LR\n'+'\n'.join(f'N{j}["Tag {i}-{j}"] --> N{j+1}["Tag {i}-{j+1}"]' for j in range(edges))+'\n' for i in range(n)]
def suite(sources,mode):
 out=[];times=[];rss=[];p=None;t0=time.perf_counter_ns()
 try:
  for i,s in enumerate(sources):
   t=time.perf_counter_ns()
   if p is None:p=start()
   x=run_job(p,s);times.append((time.perf_counter_ns()-t)/1e6);out.append(x);rss.append(pss(p))
   if mode=='cold':stop(p);p=None
  if p is not None:stop(p);p=None
 finally:
  if p is not None:stop(p)
 return out,times,rss,(time.perf_counter_ns()-t0)/1e6
for edges,n in [(1,6),(30,4)]:
 sources=work(n,edges); rng=random.Random(9);groups={k:[] for k in ('cold','warm')};expected=None
 for i in range(7):
  order=list(groups);rng.shuffle(order)
  for m in order:
   out,t,r,total=suite(sources,m)
   if expected is None:expected=out
   assert out==expected,(m,i,out,expected)
   groups[m].append((t,r,total))
 print(f'edges={edges} jobs={n} outputs={expected}',flush=True)
 for m,runs in groups.items():
  total=[x[2] for x in runs];phase=[sum(x[0]) for x in runs];anon=[max((d.get('Pss_Anon',0) for d in x[1]),default=0) for x in runs];p=[max((d.get('Pss',0) for d in x[1]),default=0) for x in runs];print(m,'total_ms',total,'median',statistics.median(total),'reply_ms',phase,'median',statistics.median(phase),'PssKiB_max_after_reply',p,'median',statistics.median(p),'PssAnonKiB',anon,'median',statistics.median(anon),'individual_ms', [x[0] for x in runs],flush=True)
