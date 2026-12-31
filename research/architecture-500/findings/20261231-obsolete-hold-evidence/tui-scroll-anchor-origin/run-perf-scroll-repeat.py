from pathlib import Path
import hashlib,json,os,re,statistics,subprocess,sys,time,shutil
p=Path(os.environ["ANCHOR_WORK_DIR"]).resolve()
root=Path(os.environ["TUI_SOURCE_DIR"]).resolve()
old=Path(sys.argv[1]).resolve();old_sha=sys.argv[2];new=Path(sys.argv[3]).resolve();new_sha=sys.argv[4]
def sha(f):
 h=hashlib.sha256()
 with f.open('rb') as s:
  for chunk in iter(lambda:s.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
assert old_sha!=new_sha and sha(old)==old_sha and sha(new)==new_sha
out=p/'actual-perf-scroll-repeat';out.mkdir(exist_ok=False)
metrics=['cpu_ms','wall_ms','allocations','bytes','peak','kept','all_allocations','all_bytes','all_peak']
rows=[]
for pair in range(12):
 order=['A0','A1','B'];order=order[pair%3:]+order[:pair%3]
 for label in order:
  binary,expected=(new,new_sha) if label=='B' else (old,old_sha)
  assert sha(binary)==expected
  space=out/f'pair-{pair}-{label}';space.mkdir()
  env=os.environ.copy();env.pop('OPENCODE_PERF_SITES',None)
  for var,name in [('HOME','home'),('TMPDIR','tmp'),('XDG_CONFIG_HOME','config'),('XDG_CACHE_HOME','cache'),('XDG_STATE_HOME','state'),('XDG_DATA_HOME','data')]:
   d=space/name;d.mkdir();env[var]=str(d)
  if shutil.disk_usage(out).free<64*1024*1024:raise SystemExit('low temp space before fresh process')
  start=time.monotonic();cmd=['taskset','-c','8',str(binary),'--ignored','--exact','perf::scroll','--nocapture','--test-threads=1']
  with (space/'run.log').open('wb') as log:
   try: r=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
   except subprocess.TimeoutExpired: raise SystemExit(f'timed out {pair}:{label}; preserve raw log')
  log=(space/'run.log').read_text(errors='replace'); vals=[]
  for line in log.splitlines():
   m=re.fullmatch(r'(?:test perf::scroll \.\.\. )?PERF (\{.*\})',line.strip())
   if m:vals.append(json.loads(m.group(1)))
  assert r.returncode==0 and '1 passed; 0 failed' in log and len(vals)==1 and vals[0]['scenario']=='scroll' and vals[0]['units']==403,(pair,label,r.returncode,log)
  row={'pair':pair,'label':label,'artifact_sha':expected,'external_wall_s':time.monotonic()-start,'perf':vals[0],'raw_sha256':sha(space/'run.log')}
  (space/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row)
  (out/'results.json').write_text(json.dumps(rows,indent=2)+'\n'); print('SCROLL_AB',json.dumps(row,separators=(',',':')),flush=True)
stats={}
for metric in metrics:
 if any(metric not in x['perf'] or x['perf'][metric] is None for x in rows):continue
 by={label:{x['pair']:x['perf'][metric] for x in rows if x['label']==label} for label in ['A0','A1','B']}
 ratios=lambda a,b:[by[a][i]/by[b][i] for i in range(12) if by[b][i]>0]
 def med_ratio(a,b):
  vals=ratios(a,b);return statistics.median(vals) if vals else None
 stats[metric]={'medians':[statistics.median(by[l].values()) for l in ['A0','A1','B']], 'AA':med_ratio('A1','A0'),'B_A0':med_ratio('B','A0'),'B_A1':med_ratio('B','A1'),'wins_A0':sum(by['B'][i]<by['A0'][i] for i in range(12)),'wins_A1':sum(by['B'][i]<by['A1'][i] for i in range(12))}
(out/'summary.json').write_text(json.dumps({'old_sha':old_sha,'new_sha':new_sha,'runs':len(rows),'stats':stats},indent=2)+'\n');print('SCROLL_AB_DONE',len(rows),json.dumps(stats),flush=True)
