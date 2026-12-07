"""Exercise real tool write and context-provider retrieval in two synthetic workspaces."""
import argparse,hashlib,json,os,pathlib,resource,shutil,signal,sqlite3,subprocess,tempfile,time,uuid
ap=argparse.ArgumentParser(description=__doc__)
for name in ('cli','memory','reference','storage','runtime','witness','scratch'):
 ap.add_argument('--'+name,required=True,type=pathlib.Path)
args=ap.parse_args()
if not __debug__: ap.error('run without Python optimization; assertions are required')
P=args.scratch.resolve()
if not P.is_dir() or any(P.iterdir()): ap.error('--scratch must be a new empty directory')
pins={
 'cli':'ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52',
 'memory':'f3a16460d2e5441b092285c1b6855ee500243c1bb981388ff0fe022a737daf8a',
 'reference':'2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c',
 'storage':'9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06',
 'runtime':'1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048',
 'witness':'bb2429e1de1d9639e8f45b46a1a51756aa3fb8962fde464d7d33efd18ad8281d'}
bins={k:(getattr(args,k).resolve(strict=True),h) for k,h in pins.items()}
for k,(f,h) in bins.items():
 with f.open('rb') as s:assert hashlib.file_digest(s,'sha256').hexdigest()==h,(k,f)
cli,mem,ref,store=[str(bins[k][0]) for k in ('cli','memory','reference','storage')]
min_ws=min_tmp=10**15; peak=0
def guard():
 global min_ws,min_tmp,peak
 min_ws=min(min_ws,shutil.disk_usage(P).free);min_tmp=min(min_tmp,shutil.disk_usage('/tmp').free)
 peak=max(peak,sum(f.stat().st_size for f in P.rglob('*') if f.is_file()))
 assert min(min_ws,min_tmp)>=2*1024**3 and peak<30*1024**2,(min_ws,min_tmp,peak)
guard()
source=bins['runtime'][0]
def cap():resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
with tempfile.TemporaryDirectory(dir=P,prefix='isolated-') as td:
 t=pathlib.Path(td); shutil.copyfile(source,t/'component_runtime.py');shutil.copyfile(bins['witness'][0],t/'witness.py')
 runid=uuid.uuid4().hex[:16]; evidence=[]
 for side in ('A','B'):
  ws=t/side;ws.mkdir(); (ws/'tmp').mkdir()
  cfg={'active_provider':'fake','providers':{'fake':{'provider':'fake','model':'fake-tool-model'}},'tools':{'enabled':['remember_fact']},'modules':{'workflow':'state_fixture','policy':'ask_write','context':'simple','session_storage':'jsonl'},'components':{'driver':{'command':'/usr/bin/python3','args':['-B',str(t/'witness.py')],'exports':{'workflow':{'state_fixture':{}}}},'ref':{'command':ref,'exports':{'policy':{'ask_write':{}},'context':{'simple':{}},'model':{'fake':{}}}},'storage':{'command':store,'exports':{'session_storage':{'jsonl':{}}}},'memory':{'command':mem,'cwd':str(ws),'exports':{'tool':{'sqlite_memory':{}},'context_provider':{'sqlite_memory':{}}}}},'module_config':{'policy':{'ask_write':{'allow':['remember_fact'],'ask_before':[]}},'model':{'fake':{'implementation':'fake'}},'context':{'simple':{'memory_provider':'sqlite_memory','max_search_results':0}}}}
  (ws/'profile.json').write_text(json.dumps(cfg))
 for i,(side,mode) in enumerate([('A','write'),('B','empty'),('B','write'),('A','read'),('B','read')]):
  ws=t/side; receipt='matrix'+runid; contents=receipt+' '+side
  env=dict(PATH='/usr/bin:/bin',LANG='C',TMPDIR=str(ws/'tmp'),**{k:str(ws) for k in ['HOME','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_DATA_HOME','PROTEUS_HOME']})
  # An identical query in A and B must produce two different workspace-owned chunks.
  task=('store '+contents if mode=='write' else receipt)
  argv=[cli,'--config',str(ws/'profile.json'),'--cwd',str(ws),'--new-session',task]
  with (P/('launch-%d.log'%i)).open('wb') as f:
   p=subprocess.Popen(argv,stdout=f,stderr=f,stdin=subprocess.DEVNULL,cwd=ws,env=env,start_new_session=True,preexec_fn=cap)
   until=time.monotonic()+22
   try:
    while p.poll() is None:
     guard(); assert time.monotonic()<until,'native CLI timeout'; time.sleep(.10)
   finally:
    if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.wait()
  log=(P/('launch-%d.log'%i)).read_text()
  assert p.returncode==0,(p.returncode,log[-1400:])
  rows=[json.loads(v[len('WITNESS '):]) for v in log.splitlines() if v.startswith('WITNESS ')]
  expected=({'write':True} if mode=='write' else [] if mode=='empty' else [{'content':contents,'source':'memory:fact','metadata':{'scope':'fixture'}}])
  assert len(rows)>=1 and all(v==expected for v in rows),(rows,expected,log[-1500:])
  evidence.append({'side':side,'action':mode,'observed':rows[0],'exit_code':p.returncode})
 # Independent read-only storage oracle; no user homes opened.
 for side in ('A','B'):
  db=t/side/'.proteus/memory.sqlite'; assert db.is_file()
  with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as conn:
   assert conn.execute('select content from memory_items').fetchall()==[(receipt+' '+side,)]
 guard()
 (P/'result.json').write_text(json.dumps(dict(passed=True,core_tree='b657aa95ab8ef9e92f8a7f65aa19925a17960733',modules_memory_tree='514a470985cd13473e3a8b7d5d915c087f1f8f01',sha256={k:v[1] for k,v in bins.items()},cases=evidence,workspace_min_free=min_ws,tmp_min_free=min_tmp,scratch_peak_bytes=peak),indent=2)+'\n')
