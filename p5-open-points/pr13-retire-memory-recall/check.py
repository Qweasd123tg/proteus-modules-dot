"""Exercise real tool write and context-provider retrieval in one cold-retired memory reader and an unchanged sibling workspace."""
import argparse,hashlib,json,os,pathlib,resource,shutil,signal,sqlite3,subprocess,tempfile,time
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
 'witness':'9914b3f89c50b6e49759ba8518920c2ff7c4300a28118098bb725066dd125821'}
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

 receipt='matrix941af5a294ac0c5d'
 evidence=[]
 states={}
 for side in ("A","B"):
  ws=t/side; ws.mkdir(); (ws/"tmp").mkdir()
  cfg={'active_provider':'fake','providers':{'fake':{'provider':'fake','model':'fake-tool-model'}},'tools':{'enabled':['remember_fact']},'modules':{'workflow':'state_fixture','policy':'ask_write','context':'simple','session_storage':'jsonl'},'components':{'driver':{'command':'/usr/bin/python3','args':['-B',str(t/'witness.py')],'exports':{'workflow':{'state_fixture':{}}}},'ref':{'command':ref,'exports':{'policy':{'ask_write':{}},'context':{'simple':{}},'model':{'fake':{}}}},'storage':{'command':store,'exports':{'session_storage':{'jsonl':{}}}},'memory':{'command':mem,'cwd':str(ws),'exports':{'tool':{'sqlite_memory':{}},'context_provider':{'sqlite_memory':{}}}}},'module_config':{'policy':{'ask_write':{'allow':['remember_fact'],'ask_before':[]}},'model':{'fake':{'implementation':'fake'}},'context':{'simple':{'memory_provider':'sqlite_memory','max_search_results':0}}}}
  states[side] = cfg
  (ws/'profile.json').write_text(json.dumps(cfg))

 def run(side, stage, write=None, expect_rows=()):
  ws=t/side
  env=dict(PATH='/usr/bin:/bin',LANG='C',TMPDIR=str(ws/'tmp'),**{k:str(ws) for k in ['HOME','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_DATA_HOME','PROTEUS_HOME']})
  task=('store '+receipt+' '+write) if write is not None else receipt
  argv=[cli,'--config',str(ws/'profile.json'),'--cwd',str(ws),'--new-session',task]
  with (P/(stage+'.log')).open('wb') as f:
   p=subprocess.Popen(argv,stdout=f,stderr=f,stdin=subprocess.DEVNULL,cwd=ws,env=env,start_new_session=True,preexec_fn=cap)
   until=time.monotonic()+22
   try:
    while p.poll() is None:
     guard(); assert time.monotonic()<until,'native CLI timeout'; time.sleep(.10)
   finally:
    if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.wait()
  log=(P/(stage+'.log')).read_text()
  assert p.returncode==0,(p.returncode,log[-1400:])
  rows=[json.loads(v[len('WITNESS '):]) for v in log.splitlines() if v.startswith('WITNESS ')]
  expected=[{'content':receipt+' '+name,'source':'memory:fact','metadata':{'scope':'fixture'}} for name in expect_rows]
  observed=lambda row: row if write is not None else sorted(row,key=lambda r:r['content'])
  assert rows and all(observed(row)==({'write':True} if write is not None else expected) for row in rows),(rows,expected,log[-1500:])
  evidence.append({'workspace':side,'phase':stage,'observed':write if write is not None else list(expect_rows),'exit_code':p.returncode})

 def db(side):
  return t/side/'.proteus/memory.sqlite'
 def read_bytes(side):
  return hashlib.sha256(db(side).read_bytes()).hexdigest()
 def contents(side):
  with sqlite3.connect(db(side).as_uri()+'?mode=ro',uri=True) as conn:
   return conn.execute('SELECT kind, content, metadata FROM memory_items ORDER BY id').fetchall()
 def exact_rows(*names):
  return [('fact',receipt+' '+name,'{"scope":"fixture"}') for name in names]

 run('A','seed-a',write='A1')
 run('B','seed-b',write='B1')
 a0,b0=read_bytes('A'),read_bytes('B')
 assert contents('A')==exact_rows('A1') and contents('B')==exact_rows('B1')
 run('A','a-reader-live',expect_rows=('A1',))
 assert read_bytes('A')==a0 and read_bytes('B')==b0

 profile=t/'A'/'profile.json'
 original=profile.read_bytes()
 cfg=states['A']
 removed_export=cfg['components']['memory']['exports'].pop('context_provider')
 removed_selection=cfg['module_config']['context']['simple'].pop('memory_provider')
 assert cfg['components']['memory']['exports']=={'tool':{'sqlite_memory':{}}}
 profile.write_text(json.dumps(cfg))
 run('A','a-reader-retired')
 assert read_bytes('A')==a0 and read_bytes('B')==b0
 run('A','a-writer-still-live',write='A2')
 a1=read_bytes('A')
 assert a1!=a0 and read_bytes('B')==b0
 assert contents('A')==exact_rows('A1','A2')
 run('A','a-reader-stays-retired')
 assert read_bytes('A')==a1 and read_bytes('B')==b0

 cfg['components']['memory']['exports']['context_provider']=removed_export
 cfg['module_config']['context']['simple']['memory_provider']=removed_selection
 assert json.loads(original)==cfg
 profile.write_bytes(original)
 run('A','a-reader-reintroduced',expect_rows=('A1','A2'))
 run('B','b-reader-untouched',expect_rows=('B1',))
 assert contents('B')==exact_rows('B1') and read_bytes('A')==a1 and read_bytes('B')==b0
 guard()
 (P/'result.json').write_text(json.dumps(dict(
  passed=True,core_tree='b657aa95ab8ef9e92f8a7f65aa19925a17960733',
  modules_memory_tree='514a470985cd13473e3a8b7d5d915c087f1f8f01',
  sha256={k:v[1] for k,v in bins.items()},cases=evidence,
  read_only_unchanged=True,unrelated_db_unchanged=True,
  workspace_min_free=min_ws,tmp_min_free=min_tmp,scratch_peak_bytes=peak),indent=2)+'\n')
