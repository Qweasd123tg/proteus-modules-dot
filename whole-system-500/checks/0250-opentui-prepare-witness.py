"""Controlled TUI file publication; synthetic local ZIP members only, never execute a payload."""
import concurrent.futures, contextlib, errno, hashlib, io, json, os, runpy, tempfile, threading
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED
TOP=Path(__file__).resolve().parent
P='packages/cli-rs/script/opentui_native.py'
G=json.loads((TOP/'git-scope.json').read_text())
def H(b):return hashlib.sha256(b).hexdigest()
def oid(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def forbidden(*a,**kw):raise AssertionError('external operation forbidden')
def get(m,arm):
 script=TOP/m/arm/P
 assert oid(script.read_bytes())==G[m]['entries'][P][arm]
 d=runpy.run_path(str(script))['prepare'].__globals__
 d['urlopen']=d['rust_host']=forbidden
 return d
def zipdata(members):
 buf=io.BytesIO()
 with ZipFile(buf,'w',compression=ZIP_DEFLATED) as z:
  for k,b in members.items():z.writestr(k,b)
  z.writestr('irrelevant','never selected')
 return buf.getvalue()
def setup(folder,m,arm,target,variation='same',label='input',fault=''):
 mod=get(m,arm)
 platform=mod['RELEASES'][target][0]
 static='opentui-static.lib' if platform.startswith('windows') else 'libopentui.a'
 members={'opentui.h':b'inert header\n',static:b'not a binary'*11245,'LICENSE':b'license\n','AUTHORS-LIBWEBP':b'credit\n','FFMPEG-SOURCE.md':b'source\n'}
 if variation=='extra':members['NOTICE']=b'notice\n'
 elif variation!='same':members[static if variation=='static'else variation]+=b'variant'
 if fault=='license':members.pop('LICENSE')
 if fault=='static':members.pop(static)
 raw=zipdata(members) if fault!='zip'else b'not a zip'
 archive=folder/(label+'.zip')
 if fault!='offline':archive.write_bytes(raw)
 mod['RELEASES']={target:(platform,H(raw) if fault!='sha' else '1'*64)}
 mod['HEADER_FNV']=mod['header_hash'](members['opentui.h']) ^ int(fault=='header')
 content={(k if k in ('opentui.h',static) else 'licenses/'+k):b for k,b in members.items()}
 dest=folder/'opentui/current'
 def run():
  try:
   result=mod['prepare'](target,None if fault=='offline'else archive,dest,offline=True)
   assert result==dest
   return 'ok'
  except SystemExit as e:return ('refusal',str(e).replace(str(folder),'ROOT'))
  except OSError as e:return ('os',e.errno)
  except (KeyError, __import__('zipfile').BadZipFile) as e:return (type(e).__name__,str(e))
 return run,content,dest
def snapshot(out):
 return {str(f.relative_to(out)):f.read_bytes() for f in out.rglob('*') if f.is_file()}
def create(out,content):
 for k,v in content.items():
  p=out/k;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(v)
def assertclean(out):
 if out.parent.exists():assert set(out.parent.iterdir())==({out} if os.path.lexists(out)else set())
def duo(m,arm,target,first,variation):
 with tempfile.TemporaryDirectory(dir=TOP) as tmp:
  folder=Path(tmp)
  assert folder.parent==TOP
  runners=[setup(folder,m,arm,target,'same' if i==first else variation,'job'+str(i))for i in range(2)]
  dest=runners[0][2]; real=Path.rename
  local=threading.local();ids=set();gate=threading.Barrier(2,timeout=10);won=threading.Event();events=[]
  def racing_rename(src,dst):
   assert dst==dest and src.name=='native' and src.parent.parent==dest.parent
   index=local.index
   ids.add(threading.get_ident())
   gate.wait()
   if index!=first:assert won.wait(timeout=10)
   try:
    r=real(src,dst);events.append((index,'ok'));return r
   except OSError as e:
    events.append((index,e.errno));raise
   finally:
    if index==first:won.set()
  def job(index):
   local.index=index
   return runners[index][0]()
  with patch.object(Path,'rename',racing_rename), concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
   a=pool.submit(job,0);b=pool.submit(job,1)
   results=[a.result(timeout=12),b.result(timeout=12)]
  assert len(ids)==2 and len(events)==2 and events[0]==(first,'ok') and events[1][1] in (errno.ENOTEMPTY,errno.EEXIST),events
  assert results[first]=='ok' and snapshot(dest)==runners[first][1]
  loser=results[1-first]
  if arm=='before':assert loser==('os',events[1][1]),loser
  elif variation=='same':assert loser=='ok',loser
  else:assert loser==('refusal','Conflicting installation in ROOT/opentui/current. Choose a fresh --dest.'),loser
  assertclean(dest)
  return events[1][1]
def regular(m,arm,target,fault):
 with tempfile.TemporaryDirectory(dir=TOP)as tmp:
  folder=Path(tmp)
  run,content,dest=setup(folder,m,arm,target,fault=fault)
  if fault=='conflict':create(dest,{**content,'licenses/LICENSE':b'earlier data'})
  snap=snapshot(dest)
  a=run()
  if not fault:
   assert a=='ok' and snapshot(dest)==content
   identity=dest.stat().st_ino
   b=run();assert b=='ok'and snapshot(dest)==content and dest.stat().st_ino==identity
  else:
   assert a!='ok' and snapshot(dest)==snap,(target,arm,fault,a)
  assertclean(dest)
  return a
def injected(m,arm,target,number,peer):
 with tempfile.TemporaryDirectory(dir=TOP)as tmp:
  folder=Path(tmp)
  run,content,dest=setup(folder,m,arm,target)
  def fail(src,dst):
   assert dst==dest and src.name=='native' and src.parent.parent==dest.parent
   if peer=='complete':create(dest,content)
   if peer=='file':dest.write_text('other')
   if peer=='link':
    sibling=folder/'other';create(sibling,content);dest.symlink_to(sibling,target_is_directory=True)
   if peer=='partial':create(dest,{'opentui.h':content['opentui.h']})
   raise OSError(number,os.strerror(number))
  with patch.object(Path,'rename',fail):out=run()
  coll=number in (errno.EEXIST,errno.ENOTEMPTY)
  if coll and arm=='after' and peer=='complete':assert out=='ok'
  elif coll and arm=='after' and peer=='partial':assert out[0]=='refusal'
  else:assert out==('os',number),(arm,number,peer,out)
  if peer=='complete':assert snapshot(dest)==content
  elif peer=='partial':assert snapshot(dest)=={'opentui.h':content['opentui.h']}
  elif peer=='file':assert dest.read_text()=='other'
  elif peer=='link':assert dest.is_symlink() and snapshot(folder/'other')==content
  elif peer=='absent':assert not os.path.lexists(dest)
  assertclean(dest)
  return out
results={}
for mode in ('clean','stack'):
 targets=list(get(mode,'before')['RELEASES'])
 assert len(targets)==8 and targets==list(get(mode,'after')['RELEASES'])
 ordinary=0;negative=0;inject=0;injfixed=0;match=0;different=0
 for target in targets:
  for case in ('','offline','sha','header','license','static','zip','conflict'):
   x,y=(regular(mode,arm,target,case)for arm in ('before','after'))
   assert x==y,(mode,target,case,x,y)
   if case:negative+=1
   else:ordinary+=2
 print(mode,'normal cold/warm',ordinary,'ordinary negative',negative)
 for n in (errno.EEXIST,errno.ENOTEMPTY,errno.EACCES,errno.EIO,errno.ENOSPC,errno.EPERM,errno.EBUSY,errno.EXDEV,errno.ENOENT,errno.EINVAL,errno.ENOTDIR,errno.EISDIR):
  for peer in ('absent','file','link','complete','partial'):
   x,y=(injected(mode,arm,targets[0],n,peer)for arm in ('before','after'))
   if x==y:inject+=1
   else:injfixed+=1
 assert inject==56 and injfixed==4
 print(mode,'rename fault unchanged',inject,'targeted collision',injfixed)
 codes={}
 for target in targets:
  for first in (0,1):
   for change in ('same','opentui.h','static','LICENSE','AUTHORS-LIBWEBP','FFMPEG-SOURCE.md','extra'):
    for arm in ('before','after'):
     n=duo(mode,arm,target,first,change)
     codes[n]=codes.get(n,0)+1
    if change=='same':match+=1
    else:different+=1
 print(mode,'controlled two-thread rename pairs',match,different,'platform errno counts',codes)
 results[mode]=dict(normal=ordinary,ordinary_refusals=negative,unchanged_injected=inject,collision_injected=injfixed,concurrent_matches=match,concurrent_conflicts=different,real_errno_counts=codes)
(TOP/'matrix.json').write_text(json.dumps(results,indent=2)+'\n')
