"""Synthetic only: no subprocess, Zig, download, real archive or cache."""
from contextlib import ExitStack,contextmanager
from unittest.mock import patch
from pathlib import Path
import importlib,sys,os,hashlib,json,errno,tempfile,stat,unittest,time
D=Path(__file__).resolve().parent
def guard(event,args):
 if event.startswith(("subprocess.","os.exec","os.posix_spawn","os.system","socket.","urllib.")):
  raise AssertionError(event)
sys.addaudithook(guard)
tempfile.tempdir=str(D)
def fail(label):
 raise AssertionError(label)
def put(label,old,new):
 if old!=new:raise AssertionError((label,old,new))
def module(version,arm):
 d=D/version/arm/"scripts"
 sys.path.insert(0,str(d))
 for k,v in list(sys.modules.items()):
  if getattr(v,'__file__',None) and Path(v.__file__).is_relative_to(D) and k!="__main__":sys.modules.pop(k,None)
 try:
  modules=[importlib.import_module(p)for p in ("terminal_toolchain","package_publication","smoke_portable","test_release_terminal_toolchain","test_release_smoke_report")]
  assert all(Path(m.__file__).parent==d for m in modules)
  if arm=='after':
   assert modules[0].publish_report is modules[1].publish_report is modules[2].publish_report
  return modules
 finally:
  sys.path.pop(0)
def trial(tc,name,ok=True):
 test=tc('test_'+name);result=unittest.TestResult();test.run(result)
 assert result.testsRun==1 and not result.skipped and not result.errors,(name,result.errors,result.skipped)
 if ok:assert not result.failures,(name,result.failures)
 else:assert len(result.failures)==1 and 'old' in result.failures[0][1],result.failures
def stock(before,after):
 for batch in (before,after):
  for test in ("pass_summary_exposes_the_scope_written_to_json","hardlinked_report_keeps_the_shared_inode","write_failure_keeps_previous_report_visible_and_cleans_staging"):
   trial(batch[4].ReleaseSmokeReportTests,test)
  for test in ("receipt_invalidates_when_a_verified_cache_file_changes","malformed_receipt_is_rebuilt_then_reused"):
   trial(batch[3].TerminalToolchainTests,test)
  with patch.object(after[3],"tools",batch[0]):
   trial(after[3].TerminalToolchainTests,"failed_receipt_write_keeps_a_reusable_verified_earlier_context",ok=batch is after)
class Drive:
 def __init__(self,root,shared):
  self.base=root
  self.zig=root/'stub'
  self.zig.write_bytes(b"inert")
  self.target='fixture-hash'
  self.a={'ZIG':str(self.zig),'HOME':str(root/'a'),'ZIG_GLOBAL_CACHE_DIR':str(root/'a/cache')}
  self.b={'ZIG':str(self.zig),'HOME':str(root/'b'),'ZIG_GLOBAL_CACHE_DIR':str(root/('a' if shared else 'b')/'cache')}
  self.a_cache=Path(self.a['ZIG_GLOBAL_CACHE_DIR'])/'p'/(self.target+'.tar.gz')
  self.report=root/"build/tools/ghostty-toolchain.json"
  self.calls=[]
  self.mutated=None
 def archive(self,url,path):
  assert path.is_relative_to(self.base) and url=='fixture.raw'
  self.calls.append('raw')
  if not path.exists():
   path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b"raw")
  self.raw=path
  return hashlib.sha256(path.read_bytes()).hexdigest()
 def flat(self,source,target):
  assert source==self.raw and target.parent==self.raw.parent
  self.calls.append("flat")
  target.write_bytes(b"fixture")
 def change(self,target):
  src=target.read_bytes()
  stamp=target.stat()
  if self.mutated in ('raw_inode','cache_inode'):
   alt=target.with_name('other')
   alt.write_bytes(bytes([src[0]^1])+src[1:])
   os.utime(alt,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
   os.replace(alt,target)
   assert stamp.st_ino!=target.stat().st_ino and stamp.st_mtime_ns==target.stat().st_mtime_ns
  elif self.mutated=='cache_ctime':
   time.sleep(.002)
   target.write_bytes(bytes([src[0]^1])+src[1:])
   os.utime(target,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
   assert stamp.st_ino==target.stat().st_ino and stamp.st_mtime_ns==target.stat().st_mtime_ns and stamp.st_ctime_ns!=target.stat().st_ctime_ns
  elif self.mutated=='zig_size':target.write_bytes(b"changed inert fixture")
 def zig_stdout(self,zig,environment,command,*args):
  assert zig==str(self.zig)
  self.calls.append(command)
  if command=='version':return self.version
  cache=Path(environment["ZIG_GLOBAL_CACHE_DIR"])
  if command=='env':return f".global_cache_dir = {json.dumps(str(cache))},"
  assert command=='fetch'and Path(args[0]).read_bytes()==b"fixture"
  package=cache/'p'/(self.target+'.tar.gz')
  package.parent.mkdir(parents=True,exist_ok=True)
  if not package.exists(): package.write_bytes(b"cache bytes")
  if self.mutated:
   self.change({"cache_ctime":package,"cache_inode":package,"raw_inode":self.raw,"zig_size":self.zig}[self.mutated])
  return self.target
 def run(self,t,env,mutate=None):
  self.version=t.ZIG_VERSION;self.calls=[];self.mutated=mutate
  with patch.object(t,"PACKAGES",[("fixture","fixture.raw",self.target)]),patch.object(t,"_zig_stdout",self.zig_stdout),patch.object(t,"download",self.archive),patch.object(t,"flatten_archive",self.flat):
   ret=t.prepare(self.base,env)
  assert ret==env
  return self.calls[:]
FULL=["version","env","raw","flat","fetch"]
HIT=["version"]
def norm(old,new,mask,kind):
 with tempfile.TemporaryDirectory(dir=D)as h:
  d=Drive(Path(h),False);p=d.report
  p.parent.mkdir(parents=True,exist_ok=True)
  if kind in ("ordinary","symlink","hardlink"):
   p.write_text("old");p.chmod(0o640)
  target=p
  if kind in ('symlink','dangling'):
   target=p.with_name('linked')
   if kind=='symlink':p.rename(target)
   p.symlink_to(target.name)
  if kind=='hardlink':
   alias=p.with_name('alias')
   alias.hardlink_to(p)
  original=os.umask(mask)
  try:
   assert d.run(old,d.a)==FULL
   a=p.read_bytes();permissions=stat.S_IMODE(p.stat().st_mode)
   assert d.run(old,d.a)==HIT
   if kind in ('new','dangling'):target.unlink()
   else:target.write_text('old')
   assert d.run(new,d.a)==FULL
   assert p.read_bytes()==a and p.stat().st_mode&0o777==permissions
   if kind in ('symlink','dangling'):assert p.is_symlink()and p.resolve()==target
   if kind=='hardlink':assert alias.samefile(p)and alias.read_bytes()==a
   assert d.run(new,d.a)==HIT
  finally:os.umask(original)
def fault(t,is_new,shared,mutate,case,kind):
 with tempfile.TemporaryDirectory(dir=D)as h:
  d=Drive(Path(h),shared);p=d.report
  parent=p.parent
  if kind=='symlink':
   parent.mkdir(parents=True);p.symlink_to('actual.json')
  assert d.run(t,d.a)==FULL
  before=p.read_bytes();receipt=json.loads(before)
  original={Path(k):v for k,v in receipt["files"].items()}
  assert len(original)==3 and d.a_cache in original and d.raw in original and d.zig in original
  assert t.receipt_valid(receipt,receipt["specification"]) and d.run(t,d.a)==HIT
  lock=parent/".ghostty-setup.lock";inode=lock.stat().st_ino
  listing=set(parent.iterdir());saved=Path.write_text;during=[]
  def inject(path,data,*a,**kw):
   if path!=p:assert path.parent.parent==parent and path.name=="report.json",path
   saved(path,data[:13]if case=="partial"else data,*a,**kw)
   during.append(p.read_bytes())
   raise OSError(errno.EIO,"fixture fault")
  def failreplace(path,dest):
   assert dest==p.resolve()
   during.append(p.read_bytes())
   raise OSError(errno.EIO,"fixture fault")
  with patch.object(Path,"replace",failreplace)if case=="replace"else patch.object(Path,"write_text",inject):
   try:d.run(t,d.b,mutate)
   except OSError as e:assert e.errno==errno.EIO
   else:fail('failure not propagated')
  assert d.calls==FULL
  assert len(during)==1 and set(parent.iterdir())==listing and lock.stat().st_ino==inode
  assert p.is_symlink()==(kind=='symlink')
  if is_new:assert during==[before]and p.read_bytes()==before
  else:assert during[0]!=before and p.read_bytes()!=before
  changed=[path for path,s in original.items()if t.fingerprint(path)!=s]
  assert len(changed)==int(bool(mutate)),(changed,mutate)
  assert t.receipt_valid(receipt,receipt["specification"])== (not mutate)
  assert d.run(t,d.a)==(HIT if is_new and not mutate else FULL)
  assert d.run(t,d.b)==FULL and d.run(t,d.b)==HIT
  assert d.run(t,d.a)==FULL and d.run(t,d.a)==HIT
  assert lock.stat().st_ino==inode
def batch(m):
 before=module(m,"before");after=module(m,"after")
 stock(before,after)
 old,new=before[0],after[0]
 result={"stock_smoke_per_arm":3,"stock_receipts_per_arm":2,"regression_was_red_now_green":1,"normal_byte_mode_pairs":0,"unchanged_pairs":0,"invalidated_pairs":0,"replace_failure_new_only":0}
 for mask in (0,0o002,0o022,0o027,0o077):
  for kind in ("ordinary","new","symlink","dangling","hardlink"):
   norm(old,new,mask,kind);result["normal_byte_mode_pairs"]+=1
 for shared in (False,True):
  for mutation in (None,'raw_inode','zig_size',*(['cache_inode','cache_ctime']if shared else [])):
   for kind in ("ordinary","symlink"):
    for case in ("partial","close","replace"):
     if case!="replace":fault(old,False,shared,mutation,case,kind)
     fault(new,True,shared,mutation,case,kind)
     key="replace_failure_new_only"if case=="replace"else("invalidated_pairs"if mutation else"unchanged_pairs")
     result[key]+=1
 return result
ans={m:batch(m)for m in("clean","stack")}
assert ans["clean"]==ans["stack"]
print(json.dumps(ans,indent=2));(D/'matrix.json').write_text(json.dumps(ans,indent=2)+'\n')
