import contextlib, hashlib, importlib.util, json, os, re, runpy, secrets, shutil, signal, subprocess, tempfile, time
from pathlib import Path
from urllib.parse import urlencode
D=Path(__file__).resolve().parent; W=D.parent
def require(x,msg):
 if not x: raise RuntimeError(msg)
def sha(p):
 with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def load(p,h,n):
 require(sha(p)==h,'helper changed')
 x=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(x); x.loader.exec_module(m); return m
h=load(W/'pr11e2ep-lab/installed_stock_stdio.py','b2b701ea591d446ecac7b573018bb55d8357ee64295d46040b49510f4dfbfee7','stock')
s=runpy.run_path(str(h.pinned(W,*h.HELP)))
g=load(W/'pr11e2eg-public/sealed_genesis_controller.py','cf2b21d56383845f6ac5d37590d6622e7bfb4a578237593501868c9f7a27402c','genesis')
d=g.load_durable(W/'pr11e2dz-public/durable_controller.py'); d.own_descendants()
r=d.previous(W/'pr11e2du-public/controller.py')
def info(path,n,tree,feature):
 x=json.loads(path.read_text()); p=Path(x['path'])
 require(x['tree']==tree and x['binary']==n and feature in x['features'] and not x['profile']['test']
    and p.parent==D/'exact-native' and p.name==n and p.resolve(strict=True)==p and p.stat().st_size==x['bytes'] and sha(p)==x['sha256'],'native build outside expected fixture')
 return p,x
def canned_append(prefix,rows,content):
 require(len(rows)==len(prefix)+2 and rows[:len(prefix)]==prefix,'history prefix changed or duplicated')
 a,b=rows[-2:]
 text=lambda m: ''.join(p.get('payload',{}).get('Text',{}).get('text','') for p in m['parts'])
 require(a['role']=='User' and b['role']=='Assistant' and text(a)==content and text(b).startswith('Fake final answer.'),'wrong appended text')
def sha_catalog(cfg):
 return {q.parent.name for q in (cfg.parent/'sessions').rglob('session.json')}
def live_http(core,cfg,work,env,slot,sid,phase):
 token=secrets.token_hex(32)
 e=dict(env,PROTEUS_E2D56_FIXTURE=phase)
 return ([str(core),'--config',str(cfg),'--cwd',str(work),'--resume-session',str(slot),'--expect-session-id',sid,
          'server','http','--host','127.0.0.1','--port','0','--token',token,'--ready-stdout'],e,token)
@contextlib.contextmanager
def accept_http(core,cfg,work,env,slot,sid,release,tap):
 cmd,e,token=live_http(core,cfg,work,env,slot,sid,'inspect')
 with tempfile.TemporaryFile(dir=work) as out,tempfile.TemporaryFile(dir=work) as err:
  p=subprocess.Popen(cmd,env=e,cwd=work,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
  try:
   end=time.monotonic()+20
   while (port:=s['ready_port'](s['capture'](out))) is None:
    require(p.poll() is None and time.monotonic()<end,'no ready: '+s['capture'](err)[-1000:].replace(token,'<test token>'))
    time.sleep(.02)
   require(tap in s['capture'](err),'wrong exact startup path')
   workers=h.pair(p,release)
   yield port,token,p,workers
  finally:
   # Test-only disposal; no claim about grace in this experiment.
   s['reap_on_error'](p)
   d.reap_descendants()
   r.reaped(p.pid,*(workers if 'workers' in locals() else []))
def run_one(root,core,worker,release,refer,backend):
 paths=root/backend; paths.mkdir(mode=0o700)
 work=s['directory'](paths/'workspace'); cfg=s['directory'](paths/'config')/'profile.json'
 env=s['bare_env'](paths); env['PATH']=str(release/'bin')+':/usr/bin:/bin'
 s['write_profile'](cfg,work,'proteus-session-storage-module',refer,backend)
 conf=json.loads(cfg.read_text())
 conf['components'].pop('e2d36-local-storage',None)
 for key,v in list(conf['components'].items()):
  if key!='e2d36-local-reference' and v['command']=='proteus-session-storage-module': del conf['components'][key]
 conf['components']['e2d56-storage']={'command':'proteus-session-storage-module','env_allowlist':['PATH'],
  'exports':{'session_storage':{'jsonl':{},'sqlite':{}}}}
 conf['modules'].update(workflow='coding.single_loop',context='simple',policy='allow_all')
 conf["agent_control"]={"surface":"none"}
 conf['components']['e2d36-local-reference']['exports'].update(workflow={'coding.single_loop':{}},context={'simple':{}},policy={'allow_all':{}})
 cfg.write_text(json.dumps(conf)); profile_sha=sha(cfg)
 base=cfg.parent/'sessions'; slots={}
 for tag in 'ABC':
  seen=set(base.rglob('session.json'))
  with h.session(core,cfg,work,env,release,None) as (req,p):
   require(req('history_summary')['messages']==0,'expected fresh synthetic session')
   req('send',text=backend+'-'+tag+'-seed')
   require(req('history_summary')['messages']==2,'seed missing'); workers=h.pair(p,release)
  d.reap_descendants()
  r.reaped(*workers)
  m,=set(base.rglob('session.json'))-seen
  row=json.loads(m.read_text()); sid=row['session_id']
  slots[tag]=(m.parent,sid)
 require(len({x[1] for x in slots.values()})==3,'UUID collision')
 for tag in 'AB':
  slot,sid=slots[tag]; cmd,e,token=live_http(core,cfg,work,env,slot,sid,'publish')
  resp=s['probe']('explicit synthetic transfer',cmd,work,e)
  require(resp['exit']==0 and s['ready_port'](resp['stdout']) is None and 'e2d58-fixture compatible' in resp['stderr'] and 'e2d56-fixture published genesis' in resp['stderr']
          and resp['stderr'].index('e2d58-fixture compatible') < resp['stderr'].index('e2d56-fixture published genesis'),
   'explicit transfer refused: '+resp['stderr'][-1600:].replace(token,'<test token>'))
  d.reap_descendants()
 source_files={t:slots[t][0]/('journal.sqlite' if backend=='sqlite' else 'journal.jsonl') for t in 'AB'}
 hashes={t:sha(p) for t,p in source_files.items()}
 a,_=slots['A']; wrong=slots['B'][1]
 cmd,e,token=live_http(core,cfg,work,env,a,wrong,'inspect')
 bad=s['probe']('same installed mismatched UUID',cmd,work,e)
 require(bad['exit']!=0 and s['ready_port'](bad['stdout']) is None and 'e2d56-fixture ordinary' not in bad['stderr'],
         'wrong UUID opened a neighboring chat')
 d.reap_descendants()
 counts=[]
 for tag in 'AB':
  slot,sid=slots[tag]
  parents=[]; rows=None
  for i in range(2):
   with accept_http(core,cfg,work,env,slot,sid,release,'e2d56-fixture admitted '+('genesis' if i==0 else 'anchored')) as (port,token,p,workers):
    q='/conversation?'+urlencode({'session_dir':str(slot)})
    got=s['request'](port,token,q)
    require(got['source']['session_id']==sid,'wrong UUID')
    before=got['conversation']['messages']
    if i==0: require(len(before)==2 and backend+'-'+tag+'-seed' in json.dumps(before),'wrong starting chat')
    else: require(before==rows,'wrong cold resume rows')
    txt=f'{backend}-{tag}-selected-{i+1}'
    output=s['request'](port,token,'/send',dict(id=f'e2d56-{tag}-{i+1}',text=txt,session_dir=str(slot)))
    require(output.get('ok') is True,f'{tag} actual selected turn failed: {output.get("error")!r}')
    rows=s['request'](port,token,q)['conversation']['messages']
    canned_append(before,rows,txt); parents.append(p.pid); require(workers==h.pair(p,release),'worker replaced')
  with accept_http(core,cfg,work,env,slot,sid,release,'e2d56-fixture admitted progress') as (port,token,p,workers):
   q='/conversation?'+urlencode({'session_dir':str(slot)})
   got=s['request'](port,token,q)
   require(got['source']['session_id']==sid and got['conversation']['messages']==rows and p.pid not in parents,'wrong final cold rows')
  counts.append(len(rows))
 c,sid=slots['C']
 # First prove untouched C under the real historical stock entry.
 with h.session(core,cfg,work,env,release,c) as (req,p):
  require(req('history_summary')['messages']==2,'stock C starting history changed')
  req('send',text=backend+'-ordinary-follow-up'); require(req('history_summary')['messages']==4,'stock C could not write')
 # Only use a read-only follow-up for the candidate Ordinary disposition.
 with accept_http(core,cfg,work,env,c,sid,release,'e2d56-fixture ordinary') as (port,token,p,workers):
  got=s['request'](port,token,'/conversation?'+urlencode({'session_dir':str(c)}))
  require(got['source']['session_id']==sid and len(got['conversation']['messages'])==4,'C changed at checked ordinary entry')
 # A crafted incomplete marker in a disposable fixture is not a publication.
 k=bytearray(b'proteus-installed-selection/v1\0')
 for part in (cfg.parent,work,c.name):
  data=os.fsencode(part)
  k.extend(len(data).to_bytes(8,'little')); k.extend(data)
 leaf=root/'runtime/state/session-cutover-v1'/hashlib.sha256(k).hexdigest()
 leaf.mkdir(mode=0o700)
 probe=leaf/'not-published';probe.write_bytes(b'synthetic partial marker\n')
 stock_file=c/('journal.sqlite' if backend=='sqlite' else 'journal.jsonl')
 before=sha(stock_file)
 cmd,e,token=live_http(core,cfg,work,env,c,sid,'inspect')
 bad=s['probe']('same installed incomplete slot',cmd,work,e)
 require(bad['exit']!=0 and s['ready_port'](bad['stdout']) is None
    and 'e2d56-fixture ordinary' not in bad['stderr'] and sha(stock_file)==before and probe.read_bytes()==b'synthetic partial marker\n',
    'incomplete selected slot unexpectedly became writable')
 d.reap_descendants()
 require(all(sha(p)==hashes[t] for t,p in source_files.items()),'selected writes changed old donor journal')
 require(sha(cfg)==profile_sha and sha_catalog(cfg)=={x[0].name for x in slots.values()},'profile or catalog changed')
 return dict(backend=backend,selected_chats=2,selected_counts=counts,ordinary_rows=4,stock_preserved=True,partial_c_refused=True,wrong_uuid_refused=True,donor_journals_unchanged=True)
def preflight_refusal(root,core,release,refer,backend):
 paths=root/backend; paths.mkdir(mode=0o700)
 work=s['directory'](paths/'workspace'); cfg=s['directory'](paths/'config')/'profile.json'
 env=s['bare_env'](paths); env['PATH']=str(release/'bin')+':/usr/bin:/bin'
 s['write_profile'](cfg,work,'proteus-session-storage-module',refer,backend)
 conf=json.loads(cfg.read_text())
 conf['components'].pop('e2d36-stock-storage')
 conf['components']['e2d56-storage']={'command':'proteus-session-storage-module','env_allowlist':['PATH'],
  'exports':{'session_storage':{'jsonl':{},'sqlite':{}}}}
 conf['modules'].update(workflow='coding.single_loop',context='simple',policy='allow_all')
 conf['agent_control']={'surface':'none'}
 conf['components']['e2d36-local-reference']['exports'].update(workflow={'coding.single_loop':{}},context={'simple':{}},policy={'allow_all':{}})
 cfg.write_text(json.dumps(conf)); digest=sha(cfg)
 with h.session(core,cfg,work,env,release,None) as (req,p):
  req('send',text='stock seed before refused transfer')
  require(req('history_summary')['messages']==2,'negative seed not saved')
  workers=h.pair(p,release)
 d.reap_descendants(); r.reaped(*workers)
 metadata,=list((cfg.parent/'sessions').rglob('session.json'))
 slot=metadata.parent; sid=json.loads(metadata.read_text())['session_id']
 state=root/'runtime/state/session-cutover-v1'
 def stock():
  files=sorted(p for p in slot.iterdir() if p.is_file())
  files+=sorted(p for p in slot.parent.glob(f".{slot.name}.*") if p.is_file())
  require(metadata in files and slot.parent/f".{slot.name}.storage-control.json" in files,'missing exact control')
  return {str(f):sha(f) for f in files}
 before=stock(); inode=slot.stat().st_ino
 require(not any(state.iterdir()),'negative scope was not fresh')
 cmd,e,token=live_http(core,cfg,work,env,slot,sid,'publish')
 probe=s['probe']('older worker cannot pass selected probe',cmd,work,e)
 require(probe['exit']!=0 and s['ready_port'](probe['stdout']) is None
    and 'e2d56-fixture published' not in probe['stderr'] and 'e2d58-fixture compatible' not in probe['stderr']
    and 'selected worker compatibility probe failed' in probe['stderr'],
    'unsupported preflight did not refuse before publish: '+probe['stderr'][-1300:].replace(token,'<test token>'))
 d.reap_descendants()
 require(not any(state.iterdir()) and stock()==before,'refused preflight changed the stock record or created a transfer leaf')
 with h.session(core,cfg,work,env,release,slot) as (req,p):
  require(req('history_summary')['messages']==2,'refusal lost original history')
  req('send',text='stock follow-up after refused transfer')
  require(req('history_summary')['messages']==4,'ordinary writer lost ability to append')
  workers=h.pair(p,release)
 d.reap_descendants(); r.reaped(*workers)
 with h.session(core,cfg,work,env,release,slot) as (req,p):
  require(req('history_summary')['messages']==4,'ordinary follow-up lost after exit')
 require(sha(cfg)==digest and slot.stat().st_ino==inode and json.loads(metadata.read_text())['session_id']==sid
     and sha_catalog(cfg)=={slot.name} and not any(state.iterdir()),'refusal changed session identity or scope')
 return dict(backend=backend,rows=[2,4,4],no_transfer_leaf=True,rejected_before_ready=True,ordinary_write_preserved=True)

def main():
 import argparse
 a=argparse.ArgumentParser(); a.add_argument('--core-tree',required=True); a.add_argument('--modules-tree',required=True)
 a.add_argument('--execute-disposable-dynamic-pair',action='store_true'); a.add_argument('--older-worker-control',action='store_true'); args=a.parse_args()
 require(args.execute_disposable_dynamic_pair,'explicit synthetic fixture flag required')
 cp,cr=info(D/'core-product.json','proteus',args.core_tree,'private-installed-e2d56')
 mp,mr=info(D/'installed-worker-product.json','proteus-session-storage-module',args.modules_tree,'private-installed-fixture')
 if args.older_worker_control:
  mp=W/'pr11e2fa-stand/exact-native/proteus-session-storage-module'
  require(sha(mp)=='8083a54e1325143a8ad75af924138385b815d011254949f0b7f8c4389055a526','old control binary changed')
  mr={'sha256':sha(mp)}
 refer=h.pinned(W,*h.REFERENCE)
 require(shutil.disk_usage('/tmp').free>(2048+16)*1024**2+cp.stat().st_size+mp.stat().st_size,'insufficient tmp space for isolated release')
 root=Path('/tmp')/('proteus-e2d56-'+secrets.token_hex(8)); root.mkdir(mode=0o700)
 try:
  os.umask(0o077)
  runtime=root/'runtime'; release=runtime/'releases'/'20261207T043000Z-1'
  (release/'bin').mkdir(parents=True,mode=0o700)
  (runtime/'state/session-cutover-v1').mkdir(parents=True,mode=0o700)
  (runtime/'current').symlink_to(release.relative_to(runtime))
  core=release/'proteus';worker=release/'bin/proteus-session-storage-module'
  for a,b in ((cp,core),(mp,worker)): shutil.copy2(a,b);require(sha(a)==sha(b),'native copy mismatch')
  if args.older_worker_control:
   results=[preflight_refusal(root,core,release,refer,kind) for kind in ('jsonl','sqlite')]
  else:
   results=[run_one(root,core,worker,release,refer,kind) for kind in ('jsonl','sqlite')]
  print('E2D56_DYNAMIC_INSTALLED='+json.dumps(dict(results=results,core=cr['sha256'],worker=mr['sha256'],
   fixture_only=True,older_worker_control=args.older_worker_control,ordinary_default_migration=False,application_install_verified=False),sort_keys=True))
 finally:
  shutil.rmtree(root)
if __name__=='__main__':main()
