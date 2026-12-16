"""Inert post-npm payload test; no installation entrypoint, executable or npm is invoked."""
import ast, contextlib, hashlib, io, json, os, runpy, shutil, tempfile, types, unittest
from pathlib import Path
TOP=Path(__file__).resolve().parent
SCOPE=json.loads((TOP/'git-scope.json').read_text())
RESULTS={}
def H(b):return hashlib.sha256(b).hexdigest()
def oid(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def stage(spec,mod):
 code=spec.read_text()
 body=next(i.body for i in ast.parse(code).body if isinstance(i,ast.FunctionDef) and i.name=='main')
 starts=[j for j,i in enumerate(body) if isinstance(i,ast.Expr)and isinstance(i.value,ast.Call)and ast.unparse(i.value.func)=='subprocess.run']
 assert len(starts)==1
 k=starts[0]
 assert ast.literal_eval(body[k].value.args[0])==['npm','ci','--ignore-scripts']+(['--omit=dev'] if mod=='pi' else [])+['--no-audit','--no-fund']
 pre=code.splitlines(keepends=True)[:body[k].end_lineno]
 post=ast.Module(body=body[k+1:],type_ignores=[])
 calls={ast.unparse(i.func)for i in ast.walk(post)if isinstance(i,ast.Call)}
 assert not any(f.startswith(('os.','subprocess.','sys.','eval','exec','__import__')) for f in calls),calls
 return ''.join(pre),compile(post,str(spec),'exec')
def snapshot(base):
 rows=[]
 if not base.exists():return rows
 for p in sorted(base.rglob('*')):
  assert not p.is_symlink()
  rows.append((str(p.relative_to(base)),oct(p.stat().st_mode&0o7777),H(p.read_bytes())if p.is_file()else '/'))
 return rows
def bodytest(version,module,code,writer,scenario,kind,seeded):
 with tempfile.TemporaryDirectory(dir=TOP,prefix='fixture Ω ') as tmp:
  root=Path(tmp).resolve()
  assert root.parent==TOP
  area=root/'Proteus sandbox'
  area.mkdir()
  a=area/'releases/20261216T120000Z-11'
  b=area/'releases/20261216T130000Z-12'
  link=area/'current'
  a.mkdir(parents=True);b.mkdir(parents=True)
  link.symlink_to(a.relative_to(area),target_is_directory=True)
  def advance():
   assert link.parent.resolve()==area and link.is_symlink() and link.resolve()==a
   assert all(x.is_relative_to(root)for x in (link,a,b)) and b.resolve()==b
   nxt=area/'next'
   nxt.symlink_to(b.relative_to(area),target_is_directory=True)
   os.replace(nxt,link)
   assert link.resolve()==b
  if scenario=='already-switched':advance()
  if kind=='direct': user=a
  elif kind=='relative': user=Path(os.path.relpath(link))
  elif kind=='alias':
   (root/'private alias').symlink_to(area,target_is_directory=True)
   user=root/'private alias/current'
  elif kind=='absolute':user=link
  else:assert False
  assert user.resolve()==(b if scenario=='already-switched' else a)
  common=root/'source'
  pi=module=='pi'
  rel='tool/pi-tools' if pi else 'workflow/opencode-runtime'
  source=common/rel
  runtime=Path('share')/(module+'-runtime')
  binary=Path('bin')/('proteus-'+module+'-module')
  meta=Path('share/modules/opencode-runtime/module.json')
  seed='model/opencode-provider/catalog-seeds'
  def put(path,data='data\n'):
   assert path.is_relative_to(root)
   path.parent.mkdir(parents=True,exist_ok=True);path.write_text(data)
  if seeded:
   for base in (a,b):
    put(base/binary,'old '+base.name)
    put(base/runtime/rel/'worker.mjs','old worker '+base.name)
    put(base/runtime/'kept-private.txt','user data')
    if not pi:put(base/meta,'old metadata')
  put(a/'untouched.txt');put(b/'untouched.txt')
  for name in ('adapter.mjs','package-entry.mjs','worker.mjs','package.json','package-lock.json','README.md','NOTICE','LICENSE.upstream','node_modules/pkg/notice'):
   if (scenario=='missing-source'and name=='NOTICE') or (scenario=='missing-modules' and name.startswith('node_modules')):continue
   put(source/name,'fixture-'+name+'\n')
  for folder in (['workflow/pi-runtime','components/pi-runtime-js','model/pi-provider'] if pi else ['model/opencode-provider'])+['components/module-runtime-js','components/model-runtime-js']:
   for name in ['marker.mjs','nested/value.mjs','tests/ignore.mjs','non-code.md']:
    put(common/folder/name,folder+'/'+name)
  if not pi:
   for name in ('module-exports.json','model-connections.json','package.json'):
    shutil.copy2(version/rel/name,source/name)
   if scenario=='invalid-preset':put(source/'model-connections.json','[{}]')
   for which in ['opencode-go','opencode']:
    if scenario!='missing-seed'or which!='opencode':
     put(common/seed/(which+'.a177c5468699a3ce48b27bc417847a0804af1564.json'),'{}\n')
  if scenario=='bad-bin':put(a/'bin','unrelated file')
  if scenario=='bad-share':put(a/'share','unrelated file')
  if scenario=='bad-meta':put(a/'share/modules','unrelated file')
  olda=snapshot(a);oldb=snapshot(b)
  expected=b if scenario=='already-switched' else a
  events=[];out=[]
  def pathstr(p):return str(p).replace(str(root),'ROOT')
  def copied(s,d):
   assert d.is_relative_to(a)or d.is_relative_to(b)
   events.append(('copy',str(s.relative_to(common)),pathstr(d)))
   res=shutil.copy2(s,d)
   if scenario=='first-copy'and len(events)==1:advance()
   if scenario=='last-shared' and s==common/'components/model-runtime-js/marker.mjs':advance()
   return res
  def copied_tree(s,d,**kw):
   assert d.is_relative_to(a)or d.is_relative_to(b)
   events.append(('tree',str(s.relative_to(common)),pathstr(d),kw))
   res=shutil.copytree(s,d,**kw)
   if scenario=='tree':advance()
   return res
  def emit(base,src):
   assert src==source and base.resolve() in (a,b)
   if scenario=='manifest':advance()
   events.append(('manifest',pathstr(base.resolve())))
   return writer(base,src)
  ns={'source':source,'modules':common,'args':types.SimpleNamespace(prefix=user),'shutil':types.SimpleNamespace(copy2=copied,copytree=copied_tree),'Path':Path,'write_module_manifest':emit,'print':lambda p:out.append(pathstr(p))}
  exc=None
  try:exec(code,ns)
  except (OSError,ValueError) as error:exc=(type(error).__name__,pathstr(error))
  newa=snapshot(a);newb=snapshot(b)
  changed=(newa!=olda,newb!=oldb)
  switched=scenario in ('first-copy','last-shared','tree','manifest')
  assert link.resolve()==(b if switched or scenario=='already-switched' else a)
  if scenario in ('normal','already-switched') or (switched and version.name=='after'):
   assert exc is None and out==[pathstr(expected/binary)],(scenario,exc,out)
   assert (expected/binary).stat().st_mode&0o777==0o755
   assert (expected/runtime/rel/'worker.mjs').read_bytes()==(source/'worker.mjs').read_bytes()
   assert changed==(expected==a,expected==b)
   if seeded:assert (expected/runtime/'kept-private.txt').read_text()=='user data'
   assert (expected/runtime/'components/model-runtime-js/nested/value.mjs').exists()!=pi
   assert not (expected/runtime/'components/model-runtime-js/tests/ignore.mjs').exists()
   if not pi:
    data=json.loads((expected/meta).read_text())
    assert data['sha256']==H((expected/binary).read_bytes()) and data['command']==[str(binary)]
    assert len(data['model_connections'])>=2
  elif not switched:
   assert exc and not out and not changed[1],(scenario,exc,out)
  return dict(events=events,stdout=out,exception=exc,changed=changed,a=newa,b=newb)
def checkedpair(m):
 arms={}
 for arm in ('before','after'):
  ver=TOP/m/arm
  for path,spec in SCOPE[m]['entries'].items():
   assert oid((ver/path).read_bytes())==spec[arm],path
  test=runpy.run_path(str(ver/'tests/test_opencode_install.py'))
  suite=unittest.TestSuite(test['OpenCodeCreationMetadata'](name)for name in ['test_manifest_describes_concrete_creation_defaults_and_wildcard_capacity','test_standalone_writer_uses_its_code_with_detached_json_only_metadata'])
  log=io.StringIO();r=unittest.TextTestRunner(stream=log).run(suite)
  assert r.testsRun==2 and r.wasSuccessful(),log.getvalue()
  print(m,arm,'2/2 existing Python metadata tests passed')
  arms[arm]=(ver,test['installer'].write_module_manifest)
 results={}
 for mod,relative in [('pi','tool/pi-tools/install.py'),('opencode','workflow/opencode-runtime/install.py')]:
  pre,before=stage(arms['before'][0]/relative,mod);post,after=stage(arms['after'][0]/relative,mod)
  assert pre==post
  def run(arm,scenario,kind='absolute',seeded=False):
   ver,writer=arms[arm]
   return bodytest(ver,mod,before if arm=='before'else after,writer,scenario,kind,seeded)
  stats={'unchanged':0,'failures':0,'repaired':0,'pre_manifest_wrong':0,'pre_manifest_missing':0}
  normal={}
  for kind in ('direct','absolute','relative','alias'):
   for seeded in (False,True):
    for scenario in (['normal'] if kind=='direct' else ['normal','already-switched']):
     x=run('before',scenario,kind,seeded);y=run('after',scenario,kind,seeded)
     assert x==y,(m,mod,scenario,kind,seeded)
     if scenario=='normal':normal[(kind,seeded)]=x
     stats['unchanged']+=1
   for scenario in ['missing-source','missing-modules','bad-bin','bad-share']+(['missing-seed','invalid-preset','bad-meta'] if mod=='opencode'else[]):
    x=run('before',scenario,kind);y=run('after',scenario,kind)
    assert x==y and x['exception'],(m,mod,scenario,kind)
    stats['failures']+=1
   if kind!='direct':
    for seeded in (False,True):
     for scenario in ['first-copy','tree','last-shared']+(['manifest'] if mod=='opencode'else[]):
      x=run('before',scenario,kind,seeded);y=run('after',scenario,kind,seeded)
      assert y==normal[(kind,seeded)],(m,mod,scenario,kind)
      if scenario=='manifest'and not seeded:
       assert x['exception'] and x['exception'][0]=='FileNotFoundError' and x['changed']==(True,False)
       stats['pre_manifest_missing']+=1
      else:
       assert not x['exception'] and x['changed']==(True,True)
       if scenario=='manifest':stats['pre_manifest_wrong']+=1
      assert x!=y
      stats['repaired']+=1
  results[mod]=stats
  print(m,mod,stats)
 return results
for name in ('clean','stack'):RESULTS[name]=checkedpair(name)
assert RESULTS['clean']==RESULTS['stack']
(TOP/'matrix.json').write_text(json.dumps(RESULTS,indent=2)+'\n')
