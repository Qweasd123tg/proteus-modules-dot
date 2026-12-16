"""Only synthetic .desktop publication; no installer, environments or launchers."""
from pathlib import Path
from contextlib import contextmanager, redirect_stdout
from unittest.mock import patch
import os,sys,hashlib,errno,tempfile,threading,stat,ctypes,unittest,json,io,importlib.util
D=Path(__file__).parent.resolve()
def reject(kind,args):
 if kind.startswith(("socket.","subprocess.","os.exec","os.posix_spawn","os.system")):raise AssertionError(kind)
sys.addaudithook(reject)
def get(path,label):
 spec=importlib.util.spec_from_file_location(label,path)
 module=importlib.util.module_from_spec(spec)
 spec.loader.exec_module(module)
 return module
def base(m):
 old=get(D/m/'before/scripts/install.py','old')
 new=get(D/m/'after/scripts/install.py','new')
 assert old.menu_entry and new.menu_entry
 os.environ.pop("XDG_DATA_HOME",None)
 rec={"ordinary":0,"preexisting":0,"write_failure_retry":0,"close_failure_retry":0,"late_existing":0,"races":0,"link_or_rename_failure":0}
 def filestate(p):
  s=p.lstat()
  return (s.st_ino,s.st_size,(s.st_mode&0o7777),s.st_mtime_ns,p.readlink() if p.is_symlink() else p.read_bytes() if p.is_file() else None)
 @contextmanager
 def data(xdg="explicit",mask=0o027):
  with tempfile.TemporaryDirectory(dir=D,prefix="menu ") as t:
   home=Path(t).resolve()
   env={"HOME":str(home)}
   if xdg=='explicit':env['XDG_DATA_HOME']=str(home/'share')
   if xdg=='empty':env['XDG_DATA_HOME']=''
   root=Path(env.get("XDG_DATA_HOME") or home/".local/share")
   folder=root/"applications"
   entry=folder/"dev.proteus.native.desktop"
   with patch.dict(os.environ,env):
    orig=os.umask(mask)
    try:yield home,entry
    finally:os.umask(orig)
 @contextmanager
 def fallback(code,entry):
  if code is None:
   yield
   return
  def nolink(src,dest):
   assert Path(src).resolve().parent.parent==entry.parent and Path(dest)==entry
   assert Path(src).is_file()
   raise OSError(code,os.strerror(code),src,None,dest)
  with patch.object(os,'link',nolink):
   yield
 def call(mod,prefix):
  assert prefix.is_relative_to(Path(os.environ["HOME"]))
  mod.menu_entry(prefix/'share/proteus',prefix)
 def clean(entry):
  assert sorted(entry.parent.iterdir())==[entry]
 def reference(prefix,entry):
  call(old,prefix)
  text=entry.read_bytes();mode=entry.stat().st_mode&0o777
  assert text.startswith(b'[Desktop Entry]\n') and text.endswith(b'StartupWMClass=dev.proteus.native\n')
  entry.unlink()
  return text,mode
 codes=(None,errno.EPERM,errno.EOPNOTSUPP,errno.EMLINK,errno.ENOSYS)
 for xdg in ("explicit","empty","unset"):
  for mask in (0,0o022,0o027,0o077):
   for name in ("p","П папка %a","quote\" tick¤$ slash\\"):
    with data(xdg,mask) as (home,e):
     p=home/name
     expected=reference(p,e)
     assert expected[1]==(0o666&~mask)
     for code in codes:
      with fallback(code,e):call(new,p)
      assert (e.read_bytes(),e.stat().st_mode&0o777)==expected
      clean(e);e.unlink()
      rec["ordinary"]+=1
 for exists in ("same","foreign","link","dangling","directory"):
  with data() as (home,e):
   p=home/'new'
   e.parent.mkdir(parents=True)
   other=home/'owner'
   other.write_text("owner")
   if exists=='same':call(old,p)
   elif exists=='foreign':e.write_text('foreign')
   elif exists=='link':e.symlink_to(other)
   elif exists=='dangling':e.symlink_to(home/'none')
   else:e.mkdir()
   orig=filestate(e),filestate(other)
   for mod in (old,new):
    out=io.StringIO()
    with redirect_stdout(out),patch.object(tempfile,'TemporaryDirectory',side_effect=AssertionError("redundant staging")):call(mod,p)
    assert out.getvalue()==f"Сохранён существующий ярлык {e}\n"
    assert (filestate(e),filestate(other))==orig
    clean(e)
   rec["preexisting"]+=1
 orig_open=Path.open
 for kind in ("write","close"):
  for cut in (1,8,24,58):
   for code in codes:
    with data() as (home,e):
     p=home/"new"
     ref=reference(p,e)[0]
     class Failing:
      def __init__(self,f):self.f=f
      def write(self,s):
       self.f.write(s[:cut] if kind=='write' else s);self.f.flush()
       if kind=='write':raise OSError(errno.ENOSPC,'synthetic short write')
     @contextmanager
     def broken(path,mode):
      assert mode=='x'
      with orig_open(path,mode) as f:yield Failing(f)
      raise OSError(errno.EIO,'synthetic close')
     for mod in (old,new):
      with fallback(code,e),patch.object(Path,'open',broken):
       try:call(mod,p)
       except OSError as exc:assert exc.errno==(errno.ENOSPC if kind=='write' else errno.EIO)
       else:raise AssertionError("expected failure")
      if mod is old:
       assert e.read_bytes()==(ref[:cut] if kind=='write' else ref)
       state=filestate(e)
       with redirect_stdout(io.StringIO()):call(old,p)
       assert filestate(e)==state
       e.unlink()
      else:
       assert not os.path.lexists(e) and list(e.parent.iterdir())==[]
       with fallback(code,e):call(new,p)
       assert e.read_bytes()==ref
       clean(e)
     rec[kind+"_failure_retry"]+=1
 for code in codes:
  with data() as (home,e):
   p=home/"new"
   e.parent.mkdir(parents=True)
   def claim(path,mode):
    assert mode=='x' and not e.exists()
    with orig_open(e,'x') as f:f.write('foreign')
    return orig_open(path,mode)
   for mod in (old,new):
    with fallback(code,e),patch.object(Path,'open',claim):
     try:call(mod,p)
     except FileExistsError:assert mod is old
     else:assert mod is new
    assert e.read_text()=='foreign';clean(e);e.unlink()
   rec["late_existing"]+=1
  for n in range(8):
   with data() as (home,e):
    a,b=home/'first',home/'second'
    choices={reference(p,e)[0] for p in [a,b]}
    barrier=threading.Barrier(2,timeout=5)
    def block(path,mode):
     assert mode=='x';barrier.wait()
     return orig_open(path,mode)
    def race(mod):
     outcomes=[]
     def runner(p):
      try:call(mod,p)
      except BaseException as exc:outcomes.append(type(exc).__name__)
      else:outcomes.append("ok")
     ts=[threading.Thread(target=runner,args=(p,)) for p in (a,b)]
     with fallback(code,e),patch.object(Path,'open',block):
      for t in ts:t.start()
      for t in ts:t.join(8);assert not t.is_alive()
     assert sorted(outcomes)==(["FileExistsError","ok"] if mod is old else ["ok","ok"]),outcomes
     assert e.read_bytes() in choices;clean(e);e.unlink()
    race(old);race(new);rec["races"]+=1
 for code in (errno.EACCES,errno.EIO,errno.ENOSPC):
  with data() as (home,e),fallback(code,e):
   try:call(new,home/'app')
   except OSError as exc:assert exc.errno==code
   else:raise AssertionError("link error swallowed")
   assert list(e.parent.iterdir())==[]
   rec["link_or_rename_failure"]+=1
 class Failure:
  def __call__(self,fd,source,fd2,target,flag):
   assert fd==fd2==-100 and Path(os.fsdecode(source)).parent.parent==e.parent and os.fsdecode(target)==str(e) and flag==1
   ctypes.set_errno(errno.EIO);return -1
 class Fallback:renameat2=Failure()
 for missing in (False,True):
  with data() as (home,e),fallback(errno.EPERM,e),patch.object(ctypes,'CDLL',return_value=object() if missing else Fallback()):
   try:call(new,home/'app')
   except OSError as exc:assert exc.errno==(errno.EPERM if missing else errno.EIO)
   else:raise AssertionError("rename error swallowed")
   assert list(e.parent.iterdir())==[]
   rec["link_or_rename_failure"]+=1
 for k in ["install","smoke_install","release_modules","release_archive"]:sys.modules.pop(k,None)
 sys.path.insert(0,str(D/m/'after/scripts'))
 try:
  tests=get(D/m/'after/scripts/test_install.py','menu_tests')
  def trial(mod):
   tests.install=mod
   result=unittest.TestResult()
   test=tests.InstallerTests('test_failed_shortcut_close_keeps_the_menu_slot_free');test.run(result)
   assert result.testsRun==1 and not result.errors,(result.errors,result.failures)
   return result.failures
  old_failure=trial(old)
  assert len(old_failure)==1 and "True is not false" in old_failure[0][1]
  assert not trial(new)
 finally:sys.path.pop(0)
 return rec
all_results={m:base(m)for m in ("clean","stack")}
assert all_results["clean"]==all_results["stack"]
print(json.dumps(all_results,indent=2),sum(all_results["clean"].values()))
(D/'matrix.json').write_text(json.dumps(all_results,indent=2)+'\n')
