"""Only the one symlink publication fragment; no installation, real profile or network."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os, json, stat, sys, subprocess, time, statistics
ROOT=Path(__file__).resolve().parent
def fragment(m,arm):
 path=ROOT/m/arm/'install.sh'
 s=path.read_text()
 a=s.index('# GNU ' if arm=='before'else '# Rename the link itself,')
 b=s.index('mv "\x24{bin_tmp}" "\x24{bin_path}"',a)
 c=s[a:b]
 assert c.count("trap '' HUP INT TERM")==1 and c.count('release_published=1')==1
 assert c.rstrip().endswith("trap 'exit 143' TERM")
 assert 'rm ' not in c and 'install.sh' not in c and 'setup'not in c
 if arm=='after':assert c.count('os.replace(')==1 and 'mv 'not in c
 else:assert c.count('mv "\x24{current_tmp}"')==1 and 'mv -Tf' in c and 'mv -h -f'in c
 assert 'python3 "'in s[:a] and 'cleanup_install()'in s[:a]
 # Read-only syntax check including all untouched portions; never execute this file.
 for shell in ('/usr/bin/dash','/usr/bin/bash'):
  subprocess.run([shell,'-n',str(path)],env={'PATH':'/usr/bin'},cwd=ROOT,check=True)
 return s[:a],c,s[b:]
START='''set -eu
current_tmp=$1
current_release=$2
release_published=0
trap 'printf "%s\\n" "$release_published"' EXIT
'''
def observe(fragment,arm,shell,scope,state,shape='absolute'):
 with TemporaryDirectory(prefix="publish spaces 'Ж'",dir=ROOT)as d:
  home=Path(d)
  assert home.parent==ROOT
  directory=home/"bundle ' X"/'Подготовка'
  old=directory/'releases/earlier';new=directory/'releases/new'
  old.mkdir(parents=True);new.mkdir(parents=True)
  old_marker=old/'marker';new_marker=new/'marker'
  old_marker.write_bytes(b'old');new_marker.write_bytes(b'new')
  stage=directory/'.current.42';current=directory/'current'
  if state!='no_src':stage.symlink_to('releases/new')
  if state in ('current','no_src','no_path'):current.symlink_to('releases/earlier')
  if state=='same':current.symlink_to('releases/new')
  if state=='dangling':current.symlink_to('releases/retired')
  if state=='file':current.write_bytes(b'old synthetic marker')
  if state=='dir':current.mkdir()
  if state=='notempty':
   current.mkdir()
   (current/'marker').write_bytes(b'directory sentinel')
  race=''
  if state=='race':
   # Insert the other successful first publication *at* the command boundary.
   # This fixture is private; both targets are inert directories in this case.
   tool='mv' if arm=='before'else'python3'
   race=tool+'() { /usr/bin/ln -s releases/earlier "$current_release"; command '+tool+' "$@"; }\n'
  cwd=home
  args=(stage,current)if shape=='absolute'else(stage.relative_to(home),current.relative_to(home))
  env={'HOME':str(home),'PATH':scope,'LC_ALL':'C.UTF-8'}
  if state=='no_path':
   assert arm=='after'
   env['PATH']=str(home/'unavailable')
  t=time.perf_counter_ns()
  p=subprocess.run([shell,'-c',START+race+fragment,'bounded-link',*args],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  elapsed=(time.perf_counter_ns()-t)/1000000
  ok=state not in ('dir','notempty','no_src','no_path')
  assert (p.returncode==0)==ok and p.stdout==(b'1\n'if ok else b'0\n'),(state,arm,p)
  assert old_marker.read_bytes()==b'old'and new_marker.read_bytes()==b'new'
  assert list(new.iterdir())==[new_marker]
  if state=='race'and arm=='before':
   assert os.readlink(current)=='releases/earlier' and current.samefile(old)
   assert (old/stage.name).is_symlink()
  else:assert list(old.iterdir())==[old_marker]
  if ok:
   if state!='race'or arm=='after':assert os.readlink(current)=='releases/new'and current.samefile(new)
   assert not os.path.lexists(stage)
   assert not p.stderr,p.stderr
  else:
   if state in ('dir','notempty'):
    assert current.is_dir()and not current.is_symlink()
    if state=='dir':assert not list(current.iterdir())
    else:assert (current/'marker').read_bytes()==b'directory sentinel'
   else:assert current.samefile(old) and os.readlink(current)=='releases/earlier'
   if state!='no_src':assert stage.is_symlink()
   if state=='no_path':assert p.returncode==127 and b'python3' in p.stderr
   else:
    assert p.returncode==1 and b'Cannot atomically replace'in p.stderr,p
    if arm=='after':assert (b'[Errno 2]'if state=='no_src'else b'[Errno 21]') in p.stderr,p
  return elapsed
def run():
 result={}
 for m in ('clean','stack'):
  x,a,y=fragment(m,'before');u,b,v=fragment(m,'after')
  assert x==u and y==v
  for shell,scope in (('/usr/bin/dash','/usr/bin'),('/usr/bin/bash',str(Path(sys.executable).parent)+':/usr/bin')):
   key=m+'/'+Path(shell).name
   r={'same':0,'race':0,'missing_python_new_only':0}
   for shape in ('absolute','relative'):
    for state in ('fresh','current','same','file','dangling','dir','notempty','no_src','race'):
     observe(a,'before',shell,scope,state,shape)
     observe(b,'after',shell,scope,state,shape)
     r['race'if state=='race'else'same']+=1
    observe(b,'after',shell,scope,'no_path',shape);r['missing_python_new_only']+=1
   print(key,r);result[key]=r
 # Dispatch overhead only, alternating order, not a full installer benchmark.
 times={'before':[],'after':[]}
 for i in range(17):
  for arm,body in [('before',a),('after',b)][::1 if i%2==0 else -1]:
   t=observe(body,arm,'/usr/bin/dash','/usr/bin','current')
   times[arm].append(t)
 print({k:statistics.median(v)for k,v in times.items()})
 (ROOT/'checks.json').write_text(json.dumps(dict(cases=result,times=times),indent=2)+'\n')
run()
