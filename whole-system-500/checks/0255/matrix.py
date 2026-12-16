"""Synthetic paths only. Use immediate source publication under a private temporary tree."""
from pathlib import Path
from contextlib import contextmanager,ExitStack
from unittest.mock import patch
import sys, json, os, hashlib, tempfile, unittest, importlib, shutil
root=Path(__file__).resolve().parent
tempfile.tempdir=str(root)
def audit(ev,args):
 if ev.startswith(('subprocess.','socket.','os.system','os.exec','os.posix_spawn','urllib.')):raise AssertionError(ev)
sys.addaudithook(audit)
def modules(m,a):
 scripts=root/m/a/'scripts'
 sys.path.insert(0,str(scripts))
 try:
  for k,v in list(sys.modules.items()):
   if k!='__main__' and getattr(v,'__file__',None)and Path(v.__file__).is_relative_to(root):sys.modules.pop(k,None)
  c,k,p=[importlib.import_module(k)for k in ('test_release_portable_compatibility','test_release_cargo_binary','package_publication')]
  assert all(Path(n.__file__).parent==scripts for n in (c,k,p))
  return c,k,p
 except:
  sys.path.pop(0)
  raise
@contextmanager
def fresh(c):
 tc=c.PortableCompatibilityTests()
 try:
  tc.setUp()
  assert tc.root.parent==root
  yield tc
 finally:tc.doCleanups()
def stock(c,k):
 names=['ready_record_checks_each_manifest_once_without_enforcing_compatibility','joint_update_repairs_incompatible_base','modules_only_keeps_legacy_copy_for_a_separate_base','old_subtree_is_copied_for_reuse_mixed_or_aliased_base','linked_or_nonordinary_subtree_keeps_legacy_copy_without_bundling','partial_updates_keep_the_source_of_the_packaged_hook_sdk','legacy_partial_without_sdk_provenance_does_not_guess_it','reuse_checks_each_staged_extension_manifest_once','extensions_only_checks_old_ready_base_before_copy']
 names2=['default_builds_only_desktop_and_preserves_whole_reused_components','reuse_preserves_package_provenance_bytes','reuse_is_exact_copy_no_resolve_build_or_metadata_rewrite','plan_has_no_source_resolution_build_limits_or_base_requirement','missing_or_incomplete_base_fails_before_build_or_resolution','protocol_mismatch_requires_explicit_extensions_before_cargo','nonexecutable_ready_component_is_rejected_before_cargo']
 for cls,ls in [(c.PortableCompatibilityTests,names),(k.PortableSelectionTests,names2)]:
  for name in ls:
   fn='test_'+name
   test=cls(fn);result=unittest.TestResult();test.run(result)
   assert result.testsRun==1 and not(result.errors or result.failures or result.skipped),(name,result.errors,result.failures,result.skipped)
 return len(names)+len(names2)
def stock_ab(m,arm,c):
 # Run exact new test body against both production variants; old fails on missing SystemExit.
 name='test_partial_update_rejects_external_base_replaced_after_preflight'
 if arm=='before':
  import ast
  new=root/m/'after/scripts/test_release_portable_compatibility.py'
  tree=ast.parse(new.read_text());fn,=[n for n in ast.walk(tree)if isinstance(n,ast.FunctionDef) and n.name==name]
  ns=dict(vars(c))
  exec(compile(ast.Module(body=[fn],type_ignores=[]),str(new),'exec'),ns)
  setattr(c.PortableCompatibilityTests,name,ns[name])
 test=c.PortableCompatibilityTests(name);result=unittest.TestResult();test.run(result)
 assert result.testsRun==1 and not(result.errors or result.skipped),(name,result.errors,result.skipped)
 if arm=='before':assert len(result.failures)==1 and "SystemExit not raised" in result.failures[0][1],result.failures
 else:assert not result.failures,result.failures
 return 'red' if arm=='before'else'green'
def preliminary():
 for m in ('clean','stack'):
  for a in ('before','after'):
   c,k,p=modules(m,a)
   try:print(m,a,stock(c,k),stock_ab(m,a,c))
   finally:sys.path.pop(0)

def seed(c,tc,path,key):
 c.seed(path,tc.state)
 st=tc.state;rec=st.read_record(path)
 for name in rec["sources"]:rec["sources"][name]["commit"]=key
 (path/'bin/proteus').write_bytes(b'core-'+key.encode())
 (path/'bin/module').write_bytes(b'module-'+key.encode())
 rec["binary_sha256"]=st.binary_hashes(path,{})
 (path/'share/release-sources.json').write_text(json.dumps(rec))
 assert st.read_record(path,verify_compatibility=True)==rec
 return c.snapshot(path)
def scopes(tc):
 return {
  "desktop":["--components","desktop","--debug"],
  "core":["--components","core","--debug"],
  "modules":["--components","modules","--debug"],
  "extensions":["--components","extensions","--debug"],
  "mixed":["--components","desktop","extensions","--debug"],
  "reuse":["--reuse-binaries"],
 }
def rotate(c,tc,prod,mode,edge,variant):
 # Use production publish on private, quiescent synthetic source folders only.
 base=tc.root/"ready base";dst=tc.portable.PORTABLE
 nextbase=tc.root/"replacement"
 a=seed(c,tc,base,"A");b=seed(c,tc,nextbase,"B")
 assert base.parent==tc.root and base!=dst and not base.is_symlink()
 old=base.stat();new=nextbase.stat()
 seen=[];exchanges=[]
 original=prod._exchange
 def exchange(stage,target):
  assert stage.parent==tc.root and target==base
  out=original(stage,target)if mode=="native"else False
  exchanges.append(out)
  return out
 def swap():
  assert os.path.samestat(old,base.stat())
  with patch.object(prod,"_exchange",exchange):prod.publish(nextbase,base)
  assert os.path.samestat(new,base.stat())and c.snapshot(base)==b and not nextbase.exists()
  assert not base.with_name(base.name+'.previous').exists()
 saved=c.snapshot(dst)
 receipt=dst/'share/release-sources.json';stamp=receipt.stat()
 actual_copy=shutil.copyfile
 watched=(base/'share/release-sources.json',base/'bin/proteus')
 def mixed(src,target,*args,**kw):
  x=actual_copy(src,target,*args,**kw)
  if Path(src) in watched:
   seen.append((Path(src).name,Path(target).read_bytes()))
   if len(seen)==1:swap()
  return x
 args=(['--components','desktop','--debug']if edge=="partial"else["--reuse-binaries"])+['--base',str(base)]
 p=tc.portable
 if edge=="partial":p.limit.side_effect=swap
 with patch.object(p,'assemble',wraps=p.assemble)as ass:
  with (patch.object(shutil,'copyfile',mixed) if edge=="reuse"else ExitStack()):
   try:tc.run_main(args)
   except SystemExit as e:
    assert variant=='after'and "Ready base changed during staging" in str(e) and str(base) in str(e),e
    assert c.snapshot(dst)==saved and os.path.samestat(receipt.stat(),stamp)
    assert not any(p.BUILD.glob('Proteus.next-*')) and not (p.BUILD/'Proteus.previous').exists()
    ass.assert_not_called();p.install_desktop.assert_not_called();p.publish.assert_not_called();p.archive.assert_not_called()
   else:
    assert variant=='before'
    assert ass.call_count==int(edge=="partial") and p.publish.call_count==1
    rec=tc.state.read_record(dst,verify_compatibility=True);payload=(dst/'bin/proteus').read_bytes()
    core=rec["sources"][tc.state.SOURCE_NAMES["core"]]["commit"];digest=rec["binary_sha256"]["proteus"]
    assert payload!=b'core-'+core.encode()
    if edge=="partial":
     assert payload==b'core-B'and core=='A'and digest==hashlib.sha256(payload).hexdigest()
    else:
     assert digest==hashlib.sha256(b'core-'+core.encode()).hexdigest() and digest!=hashlib.sha256(payload).hexdigest()
 assert len(exchanges)==1
 if edge=="reuse":assert len(seen)==2 and seen[0][0]!=seen[1][0]
 assert c.snapshot(base)==b and not (tc.root/'.ready base.update.lock').exists()
 return exchanges[0]

def equal(tc,c,scope,layout):
 container=tc.root/'read-only source'
 src=container/'ready base'
 initial=seed(c,tc,src,'A')
 dst=tc.portable.PORTABLE
 expected=c.snapshot(dst)
 p=tc.portable
 requested=src
 target=tc.root/'alias'
 if layout=='alias':
  target.symlink_to(src,target_is_directory=True)
  requested=target
  if scope!='reuse':
   other=tc.root/'new destination'
   seed(c,tc,other,'B')
   def retarget():
    assert target.resolve()==src
    target.unlink()
    target.symlink_to(other,target_is_directory=True)
   p.limit.side_effect=retarget
 dirs=[src]+[x for x in src.rglob('*') if x.is_dir()]
 readonly=scope=='reuse' and layout=='readonly'
 original={x:x.stat().st_mode&0o777 for x in [container,*src.rglob('*'),src]}
 if readonly:
  for f,mode in original.items():
   if f!=container and f.is_file():f.chmod(mode&~0o222)
  for d in reversed(dirs):d.chmod(0o555)
 container.chmod(0o555)
 snapshot=c.snapshot(src)
 inode=src.stat()
 try:
  flags=scopes(tc)[scope]+['--base',str(requested)]
  with ExitStack()as ctx:
   if hasattr(p,'_base_identity'):
    observe=ctx.enter_context(patch.object(p,'_base_identity',wraps=p._base_identity))
   tc.run_main(flags)
   if hasattr(p,'_base_identity'):
    assert [ca.args for ca in observe.call_args_list]==[(src,),(src,)]
  assert snapshot==c.snapshot(src)and os.path.samestat(inode,src.stat())
  assert list(container.iterdir())==[src]
  assert not list(p.BUILD.glob("Proteus.next-*"))and not (p.BUILD/'Proteus.previous').exists()
  assert (p.BUILD/'.Proteus.update.lock').is_file()
  rec=tc.state.read_record(dst,verify_compatibility=True)
  if scope=="reuse":
   assert c.snapshot(dst)==snapshot
   assert rec['sources'][tc.state.SOURCE_NAMES['core']]['commit']=='A'
   p.limit.assert_not_called()
  else:
   assert rec['build_mode']=='partial'
   if scope!='core':
    assert rec['sources'][tc.state.SOURCE_NAMES['core']]['commit']=='A'
    assert (dst/'bin/proteus').read_bytes()==b'core-A'
   if layout=='alias':assert target.resolve()==other
  return c.snapshot(dst)
 finally:
  container.chmod(original[container])
  if readonly:
   for f in dirs:f.chmod(original[f])
   for f,mode in original.items():
    if f.is_file():f.chmod(mode)
def stable(tc,c,route):
 p=tc.portable
 with ExitStack()as ctx:
  if hasattr(p,'_base_identity'):ctx.enter_context(patch.object(p,'_base_identity',side_effect=AssertionError("source guard out of scope")))
  if route=='plan':tc.run_main(['--base',str(tc.root/'missing'),'--plan'])
  if route=='own':tc.run_main(['--components','desktop','--debug'])
  if route=='same':tc.run_main(['--base',str(p.PORTABLE),'--reuse-binaries'])
  if route=='bootstrap':tc.run_main(['--base',str(tc.root/'missing'),'--full','--debug'])
 return c.snapshot(p.PORTABLE)
def refusal(tc,c):
 p=tc.portable
 saved=c.snapshot(p.PORTABLE);base=tc.root/'missing'
 try:tc.run_main(['--base',str(base),'--components','desktop','--debug'])
 except SystemExit as e:
  assert 'No complete ready portable' in str(e)and '--full' in str(e)
  assert c.snapshot(p.PORTABLE)==saved and not base.exists()
  p.limit.assert_not_called();p.publish.assert_not_called()
  return str(e).replace(str(tc.root),'ROOT')
 raise AssertionError("invalid input accepted")
def go():
 reports={}
 for m in ('clean','stack'):
  pairs={}; normal=0; shortcuts=0
  for arm in ('before','after'):
   c,k,p=modules(m,arm)
   try:
    accepted=stock(c,k)
    status=stock_ab(m,arm,c)
    native=fallback=0
    for mode in ('native','fallback'):
     for edge in ('partial','reuse'):
      for repeat in range(3):
       with fresh(c)as tc:
        actual=rotate(c,tc,p,mode,edge,arm)
        assert actual==(mode=='native')
        native+=actual
        fallback+=not actual
    one={}
    for layout in ('external','alias','readonly'):
     for scope in ('desktop','core','extensions','modules','mixed','reuse'):
      if layout=='readonly' and scope!='reuse':continue
      with fresh(c)as tc:one[(layout,scope)]=equal(tc,c,scope,layout)
      if arm=='after':normal+=1
    for route in ('plan','own','same','bootstrap'):
     with fresh(c)as tc:one[route]=stable(tc,c,route)
     if arm=='after':shortcuts+=1
    with fresh(c)as tc:one['missing']=refusal(tc,c)
    if arm=='before':pairs=one
    else:
     for key in pairs:assert pairs[key]==one[key],key
    print(m,arm,accepted,status,native,fallback,len(one))
   finally:sys.path.pop(0)
  reports[m]={'stock_per_arm':accepted,'partial_regression':'red→green','native_exchange_pairs':native,'fallback_pairs':fallback,'ordinary_and_alias_pairs':normal,'own_plan_and_bootstrap_pairs':shortcuts,'missing_input_pair':1}
 print(reports)
 (root/'matrix.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False)+'\n')
go()
