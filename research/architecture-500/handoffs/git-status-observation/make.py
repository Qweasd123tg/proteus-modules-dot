from pathlib import Path
import os,subprocess
base=Path(__file__).resolve().parent
env=os.environ.copy();env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null')
def git(p,*args):subprocess.run(['git','-C',str(p),*args],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
def make(k,tracked,modified,untracked,filter=False):
 p=base/k;p.mkdir(exist_ok=True)
 if (p/'.git').exists():return p
 git(p,'init','--initial-branch=fixture');git(p,'config','user.name','Fixture');git(p,'config','user.email','fixture@example.invalid')
 for i in range(tracked):(p/f't-{i:05}.txt').write_text('old\n')
 git(p,'add','.');git(p,'commit','-m','initial')
 for i in range(modified):(p/f't-{i:05}.txt').write_text('modified\n')
 for i in range(untracked):(p/f'u-{i:05}.txt').write_text('untracked\n')
 if filter:git(p,'config','filter.unused.clean','false')
 return p
make('small',16,4,8);make('wide',3000,1000,3000);make('filtered',3000,1000,3000,True);make('capped',6000,6000,0);p=make('matched',16,4,8,True);(p/'.gitattributes').write_text('t-00000.txt filter=unused\n')
