"""Try new ready patches on top of a verified checkpoint in isolated Git indexes."""
import argparse,csv,json,os,re,subprocess as sp,tempfile
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('ref')
p.add_argument('--repo',default='wave136/dot')
p.add_argument('--ledger',default='wave136/checkpoint600/ledger.tsv')
p.add_argument('--repos',default='wave136/repos')
p.add_argument('--count',default=601,type=int)
a=p.parse_args()
dot=['git','-C',str(Path(a.repo).resolve())]
def run(args,data=None,env=None,checked=True):
 r=sp.run(args,input=data,env=env,capture_output=True,check=checked)
 return r.stdout if checked else r
rev=run(dot+['rev-parse',a.ref+'^{commit}']).decode().strip()
paths=run(dot+['ls-tree','-r','--name-only',rev,'--','slim/ready']).decode().splitlines()[a.count:]
with open(a.ledger,encoding='utf-8') as f: ledger=list(csv.DictReader(f,delimiter='\t'))
roots={n:Path(a.repos,n).resolve() for n in ['core','desktop','modules','extensions']}
def git(n,*args): return ['git','-C',str(roots[n]),*args]
altfiles=run(dot+['ls-tree','-r','--name-only',rev,'--','slim/fixups']).decode().splitlines()
blobs={}
membership={n:set(run(git(n,'ls-tree','-r','--name-only','HEAD')).decode().splitlines()) for n in roots}
patches={n:[] for n in roots}
for path in paths:
 body=run(dot+['show',f'{rev}:{path}']); blobs[path]=body
 files=set(re.findall(r'^--- a/(.*)$',body.decode(),re.M))
 scores={n:len(files&items) for n,items in membership.items()}
 owners=[n for n,v in scores.items() if v==max(scores.values()) and v>0]
 explicit={'slim/ready/0641-build-one-fixture-plan.patch':'modules','slim/ready/0726-core-install-cleanup-paths.patch':'core','slim/ready/0779-core-one-launcher-header.patch':'core','slim/ready/0891-build-group-tracked-copy-directories.patch':'desktop','slim/ready/0957-build-one-selected-command-guard.patch':'extensions','slim/ready/0969-build-one-verified-package-dispatch.patch':'modules'}
 if path in explicit:
  assert explicit[path] in owners
  owners=[explicit[path]]
 if len(owners)!=1: raise SystemExit(f'ambiguous repository for {path}: {scores}')
 patches[owners[0]].append(path)
for n,root in roots.items():
 old=[r for r in ledger if r['repo']==n and r['result']=='applied']
 base=old[0]['source_base_commit']
 other=run(git(n,'rev-parse','--path-format=absolute','--git-path','objects')).decode().strip()
 with tempfile.TemporaryDirectory(prefix='wave136-proof-',dir=os.getcwd()) as d:
  objects=Path(d,'objects');objects.mkdir()
  env=os.environ|dict(GIT_INDEX_FILE=str(Path(d,'index')),GIT_OBJECT_DIRECTORY=str(objects),GIT_ALTERNATE_OBJECT_DIRECTORIES=other)
  def g(*args,data=None,checked=True): return run(git(n,*args),data,env,checked)
  def tree(): return g('write-tree').decode().strip()
  def apply(body,*args): return g('apply','--cached','--whitespace=error-all',*args,'-',data=body,checked=False)
  g('read-tree',base); start=tree(); applied=[]
  for r in old:
   body=run(dot+['show',f'{rev}:{r["tested_path"]}'])
   assert apply(body).returncode==0,r
   assert tree()==r['result_tree'], r
   applied.append(body)
  proof=[]
  before=tree()
  for path in patches[n]:
   ident=Path(path).name.split('-',1)[0]
   current=tree()
   required={'0693':'slim/fixups/0693-core-json-child-after-0682.patch'}
   test=required.get(ident,path)
   blob=blobs[path] if test==path else run(dot+['show',f'{rev}:{test}'])
   r=apply(blob)
   if ident in required and r.returncode: raise SystemExit(f'failed required variant for {path}: {r.stderr!r}')
   if r.returncode:
    als=[x for x in altfiles if Path(x).name.startswith(ident+'-')]
    for candidate in als:
     modified=run(dot+['show',f'{rev}:{candidate}'])
     g('read-tree',current)
     if apply(modified).returncode==0:
      blob=modified;test=candidate;r=None;break
   if r is None or r.returncode==0:
    proof.append(dict(path=path,test=test,state='applied',prior=current,result=tree()))
    applied.append(blob)
   else:
    g('read-tree',current)
    proof.append(dict(path=path,state='reverse' if apply(blob,'--check','-R').returncode==0 else 'blocked',prior=current))
  last=tree()
  numstat=g('diff','--numstat','-z',before,last).decode().split('\0')
  changes=[]
  for row in numstat:
   if not row: continue
   put,take,name=row.split('\t',2)
   changes.append(dict(path=name,added=None if put=='-' else int(put),removed=None if take=='-' else int(take)))
  for sent in reversed(applied):
   assert apply(sent,'-R').returncode==0
  assert start==tree()
  print(json.dumps(dict(repo=n,dot=rev,base=base,checkpoint=before,final=last,proof=proof,changes=changes)))
