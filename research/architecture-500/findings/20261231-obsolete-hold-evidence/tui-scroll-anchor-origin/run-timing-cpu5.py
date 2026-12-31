from pathlib import Path
import csv,hashlib,json,os,re,resource,statistics,subprocess,sys,time
p=Path(os.environ["ANCHOR_WORK_DIR"]).resolve(); binary=p/'linked'; h=hashlib.sha256(binary.read_bytes()).hexdigest(); assert h==sys.argv[1]
env0=os.environ.copy()
for e in ['HOME','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_DATA_HOME','TMPDIR']:
 d=p/('private-'+e.lower());d.mkdir(exist_ok=True);env0[e]=str(d)
# Product window tail40/backfill60/60-row margin; 120/240 synthetic controls plus ordinary/invalid cases.
cases=[('normal',0,30000),('normal',1,30000),('normal',2,30000),('normal',10,12000),('normal',40,5000),('normal',60,4000),('normal',120,2000),('normal',240,1000),('mixed',60,5000),('unknown',1,30000),('excluded',1,30000),('zero',1,30000),('equal',20,10000)]
re_bench=re.compile(r'BENCH mode=(\w+) case=(\w+) n=(\d+) calls=(\d+) eligible=(\d+) origin_old=(\d+) origin_new=(\d+) wall_ns=(\d+) digest=([0-9a-f]+)')
rows=[];results={}
for case,n,loops in cases:
 label=f'{case}-{n}'
 for pair in range(9):
  order=['A0','A1','B'];order=order[pair%3:]+order[:pair%3]
  for run in order:
   env=env0|{'MODE':'new' if run=='B' else 'old','CASE':case,'N':str(n),'LOOPS':str(loops)}
   before=resource.getrusage(resource.RUSAGE_CHILDREN); start=time.monotonic_ns()
   result=subprocess.run(['taskset','-c','5',str(binary),'--ignored','--exact','timing','--nocapture','--test-threads=1'],env=env,capture_output=True,text=True,timeout=120)
   elapsed=time.monotonic_ns()-start;after=resource.getrusage(resource.RUSAGE_CHILDREN)
   log=result.stdout+result.stderr; path=p/f'bench-{label}-{pair}-{run}.log';path.write_text(log)
   m=re_bench.search(log);assert result.returncode==0 and m and '1 passed' in log,(label,pair,run,log)
   mode,actual,n_actual,calls,eligible,old_orig,new_orig,wall,digest=m.groups();assert mode==env['MODE'] and actual==case and int(n_actual)==n and int(calls)==4*loops
   rows.append({'case':label,'pair':pair,'label':run,'calls':int(calls),'eligible':int(eligible),'origin_old':int(old_orig),'origin_new':int(new_orig),'wall_ns':int(wall),'child_cpu_ns':round((after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)*1e9),'external_wall_ns':elapsed,'digest':digest,'raw_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
   with (p/'timing.csv').open('w') as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
 current=[x for x in rows if x['case']==label];assert len({x['digest'] for x in current})==1 and len({x['eligible'] for x in current})==1
 stats={}
 for metric in ['wall_ns','child_cpu_ns']:
  by={k:{x['pair']:x[metric] for x in current if x['label']==k} for k in ['A0','A1','B']}
  stats[metric]={'medians':[statistics.median(by[k].values()) for k in ['A0','A1','B']],'AA':statistics.median(by['A1'][i]/by['A0'][i] for i in range(9)),'B_A0':statistics.median(by['B'][i]/by['A0'][i] for i in range(9)),'B_A1':statistics.median(by['B'][i]/by['A1'][i] for i in range(9)),'wins_A0':sum(by['B'][i]<by['A0'][i] for i in range(9)),'wins_A1':sum(by['B'][i]<by['A1'][i] for i in range(9))}
 stats['calls']=current[0]['calls'];stats['eligible']=current[0]['eligible'];stats['origin_old']=current[0]['origin_old'];stats['origin_new']=current[0]['origin_new'];results[label]=stats
 (p/'timing-summary.json').write_text(json.dumps({'artifact_sha':h,'cases':results},indent=2)); print(label,json.dumps(stats),flush=True)
