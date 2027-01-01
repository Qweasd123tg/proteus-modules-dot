from pathlib import Path
import subprocess,time,json,sys,statistics,threading,hashlib
exe=Path(sys.argv[1]); session=sys.argv[2]; cases=['big','small']; runs=int(sys.argv[3]); results=[]
for case in cases:
 h0=None
 for i in range(runs):
  for variant in (('base','candidate') if i%2==0 else ('candidate','base')):
   out=Path('out-'+variant+'.json');p=subprocess.Popen([str(sys.argv[4]) if variant=="base" and len(sys.argv)>4 else str(exe),variant,case+'.jsonl',str(out)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
   anon=[];last=0
   while p.poll() is None:
    try:
     line=next(l for l in Path(f'/proc/{p.pid}/smaps_rollup').read_text().splitlines() if l.startswith('Pss_Anon:'));anon.append(int(line.split()[1]))
    except (OSError,StopIteration): pass
    time.sleep(.005)
   stdout,stderr=p.communicate();assert p.returncode==0,(stdout,stderr)
   mode,n,ms,start,end,shared,rowb=stdout.strip().split();h=hashlib.file_digest(out.open('rb'),'sha256').hexdigest()
   if h0 is None: h0=h
   assert h==h0
   row=dict(case=case,mode=mode,n=int(n),ms=float(ms),start_kib=int(start),end_kib=int(end),peak_kib=max(anon),samples=len(anon),shared=int(shared),rowB=int(rowb),sha256=h);print(json.dumps(row),flush=True);results.append(row)
 for typ in ['base','candidate']:
  rr=[r for r in results if r['case']==case and r['mode']==typ]
  print(case,typ,[(k,statistics.median(r[k] for r in rr)) for k in ['ms','start_kib','end_kib','peak_kib','shared']],file=sys.stderr,flush=True)
Path(session+'.json').write_text(json.dumps(results,indent=2)+'\n')
