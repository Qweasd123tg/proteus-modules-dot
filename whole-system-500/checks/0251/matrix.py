"""Differential packaging with only the bounded fake-Cargo test fixture."""
from stock import load, TOP, tmp, sha, patch, json, os
from pathlib import Path
import zipfile
FIXED=1700000000
def stamp(file):
 os.utime(file,(FIXED,FIXED))
def snapshot(d):
 return {str(f.relative_to(d)):(f.stat().st_mode&0o777,sha(f.read_bytes()))for f in d.rglob('*') if f.is_file()}
def check(base,arm,mode,command,other_args,event):
 c=load(base,arm)('test_selected_zip_uses_one_exact_build_and_actual_artifact')
 c.setUp()
 try:
  assert c.root.parent==tmp
  manifest=c.package/'extension.json'
  pristine={'id':'plan','protocol':4,'command':[command,*other_args]}
  manifest.write_text(json.dumps(pristine))
  other=c.packages/'files'
  supplied=c.root/'release-cache/release'
  supplied.mkdir(parents=True)
  for name in {Path(command).name,'files'}:
   (supplied/name).write_bytes(b'prebuilt fixture')
  extra=c.packages/'external'
  extra.mkdir()
  (extra/'extension.json').write_text(json.dumps({'id':'external','command':['external-helper','with argument']}))
  (extra/'LICENSE').write_text('fixture')
  (extra/'external-helper').write_bytes(b'inert fixture')
  if event=='no-native':
   (c.package/'Cargo.toml').unlink()
   (c.package/'external-program').write_text('non-Cargo fixture')
   manifest.write_text(json.dumps(dict(pristine,command=['external-program'])))
  out=c.root/'bundle'
  if mode.startswith('bundle'):out.mkdir()
  desktop,_,cfg,installed=c.install_fixture()
  events=[c.event,c.finished]
  if mode in ('full','bundle'):
   ev2=dict(c.event,manifest_path=str(other/'Cargo.toml'),target={'kind':['bin'],'name':'files'},executable=str(other/'bin/files'))
   events=[c.event,ev2,c.finished]
  flags=['--bundle',str(out)]if mode.startswith('bundle')else['--output',str(c.dist)]
  if mode=='single':flags+=['--package','plan']
  if mode.endswith('-reuse'):flags+=['--no-build']
  if mode=='user':flags=['--install-for',str(desktop),'--package','plan']
  for f in c.root.rglob('*'):
   if f.is_file():stamp(f)
  before=(snapshot(c.dist),snapshot(out),snapshot(installed))
  stage=c.module.stage_package;stages=[]
  def change_before_copy(root,source,artifact):
   stages.append((source.name,artifact[1]if artifact is not None else None))
   if source==c.package and event not in ('normal','no-native'):
    item=pristine.copy()
    if event=='rename':item['command']=['bin/new-name']
    elif event=='empty':item['command']=[]
    elif event=='null':item['command']=None
    elif event=='missing':del item['command']
    elif event=='arg-number':item['command']=[command,42]
    elif event=='args-only':item['command']=[command,'--name','с пробелами','']
    elif event=='id-update':item['id']='changed'
    elif event=='wrong-protocol':item['protocol']=99
    elif event=='bad-json':pass
    elif event=='nonobject':item=['not an extension']
    else:raise AssertionError(event)
    manifest.write_text('{' if event=='bad-json'else json.dumps(item,ensure_ascii=False))
    stamp(manifest)
   return stage(root,source,artifact)
  error=None
  env={'XDG_CONFIG_HOME':str(cfg),'CARGO_TARGET_DIR':str(supplied.parent)}
  with patch.dict(os.environ,env),patch.object(c.module,'stage_package',change_before_copy):
   try:c.invoke(*flags,events=events)
   except SystemExit as e:error=str(e).replace(str(c.root),'ROOT')
  normalize=lambda s:s.replace(str(c.root),'ROOT')
  after=(snapshot(c.dist),snapshot(out),snapshot(installed))
  result={'err':error,'out':normalize(c.stdout.getvalue()),'stderr':normalize(c.stderr.getvalue()),'persistent':after,'calls':[a[0]for a in c.calls],'stages':stages}
  stable=event in ('normal','args-only','no-native')
  if stable:
   assert not error,(mode,event,error)
   if mode.startswith('bundle'):
    assert json.loads((out/'plan/extension.json').read_bytes())==json.loads(manifest.read_text())
    assert (out/'external/external-helper').read_bytes()==b'inert fixture'
   elif mode!='user':
    with zipfile.ZipFile(c.dist/'plan.zip')as z:
     assert z.testzip() is None and json.loads(z.read('extension.json'))==json.loads(manifest.read_text())
     if event!='no-native':assert Path(command).as_posix() in z.namelist()
   else:assert (installed/'plan/bin/plan').read_bytes()==c.binary.read_bytes()
  elif mode=='user':
   assert error and after==before,(base,arm,mode,event,error)
  elif arm=='before':
   assert not error and after!=before,(mode,event,error)
  else:
   assert error and after==before and not result['out'],(mode,event,error)
  assert not list(c.dist.glob('.package-*'))
  assert not list(c.root.glob('tmp*'))
  return result
 finally:
  c.doCleanups()
def run():
 totals={}
 for mode in ('clean','stack'):
  counts={'valid':0,'no_native':0,'stale_caught':0,'unchanged_user_refusal':0,'zip_byte_parity':0}
  for route in ('single','full','bundle','full-reuse','bundle-reuse','user'):
   group=route not in ('single','user')
   cases=['bin/plan']
   if group:cases+=['bin/alias','bin/nested/bin name','bin/./plan','bin/имя']
   for command in cases:
    for extras in ([],['--verbose','все файлы','']):
     for event in ('normal','args-only'):
      a,b=[check(mode,arm,route,command,extras,event)for arm in ('before','after')]
      assert a==b,(mode,route,command,extras,event,{k:(a[k],b[k])for k in a if a[k]!=b[k]})
      counts['valid']+=1
      if route in ('single','full','full-reuse'):counts['zip_byte_parity']+=1
   if group:
    a,b=[check(mode,arm,route,'bin/plan',[],'no-native')for arm in ('before','after')]
    assert a==b
    counts['no_native']+=1
   events=['rename','empty','missing','null','arg-number','bad-json','nonobject']
   if route=='user':events+=['id-update','wrong-protocol']
   for event in events:
    a,b=[check(mode,arm,route,'bin/plan',[],event)for arm in ('before','after')]
    assert a['calls']==b['calls'] and a['stages']==b['stages']
    if route=='user':
     assert a==b,(mode,route,event,a,b)
     counts['unchanged_user_refusal']+=1
    else:counts['stale_caught']+=1
  totals[mode]=counts
  print(mode,counts)
 (TOP/'matrix.json').write_text(json.dumps(totals,indent=2)+'\n')
if __name__=='__main__':run()
