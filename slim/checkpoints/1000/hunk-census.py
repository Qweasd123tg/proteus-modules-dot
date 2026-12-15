"""Count individual Git patch hunks, never reconstruct or modify a worktree."""
import collections,json,re,sys,subprocess
from pathlib import PurePosixPath
repo,revision=sys.argv[1:3]
git=['git','-C',repo]
ready=subprocess.check_output(git+['ls-tree','-r','--name-only',revision,'--','slim/ready']).decode().splitlines()
lang=set('rs ts tsx js mjs cjs py sh c cpp h zig go css swift kt ps1 bash'.split())
def category(name):
 p=PurePosixPath(name.lower());f=p.name;dirs=set(p.parts[:-1])
 if p.suffix[1:] not in lang:return 'non_code_paths'
 if dirs&{'vendor','third_party','node_modules','generated','dist'} or f.endswith(('.min.js','.bundle.js')):return 'vendor_or_generated_paths'
 if dirs&{'tests','test','fixtures','benches','examples','testdata'} or f in {'tests.rs','test.rs'} or f.startswith('test_') or f.endswith(('_test.rs','.test.ts','.test.js','.spec.ts')):return 'test_example_paths'
 if (dirs&{'scripts','.github','build','tools'} and 'src' not in dirs) or f=='build.rs':return 'tooling_paths'
 return 'remaining_source_paths'
p=subprocess.Popen(git+['cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
buckets=collections.defaultdict(lambda: collections.Counter())
patches=collections.Counter();excluded=[]
for path in ready:
 if re.match(r'slim/ready/0291-',path): excluded.append(path);continue
 p.stdin.write((revision+':'+path+'\n').encode());p.stdin.flush()
 _,k,n=p.stdout.readline().split();assert k==b'blob'
 patch=p.stdout.read(int(n));assert p.stdout.read(1)==b'\n'
 rows=subprocess.check_output(['git','apply','--numstat','-z','--no-index','-'],input=patch,cwd='/tmp').split(b'\x00')
 delta=0;i=0
 while i<len(rows)-1:
  a,d,name=rows[i].split(b'\t',2);i+=1
  if not name:
   name=rows[i+1];i+=2
  for kind in ('all_paths',category(name.decode())):
   if a==b'-':buckets[kind]['binary_paths']+=1; assert d==b'-'
   else:buckets[kind]['added']+=int(a);buckets[kind]['removed']+=int(d);buckets[kind]['net']+=int(a)-int(d)
  if a!=b'-':delta+=int(a)-int(d)
 patches['net_negative' if delta<0 else 'net_positive' if delta>0 else 'neutral']+=1
p.stdin.close();assert p.wait()==0
print(json.dumps(dict(revision=revision,total_archive_files=len(ready),excluded_semantic_duplicate=excluded,counted=sum(patches.values()),patches=patches,groups=dict(buckets)),indent=2,ensure_ascii=False))
