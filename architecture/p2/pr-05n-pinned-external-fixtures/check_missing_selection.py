#!/usr/bin/env python3
"""Private fixture selection: missing and mismatched known fixture, no fallback."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
def sha(p):
 with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
 assert len(sys.argv)==8,"CORE CORE_SHA FOLD FOLD_SHA STORE STORE_SHA SCRATCH"
 host,fold,store=(Path(sys.argv[i]).resolve(strict=True) for i in (1,3,5))
 for p,i in ((host,2),(fold,4),(store,6)):assert sha(p)==sys.argv[i]
 scratch=Path(sys.argv[7]).resolve(strict=True)
 outcome={}
 with tempfile.TemporaryDirectory(dir=scratch,prefix="no-fallback-") as tmp:
  r=Path(tmp)
  for test,expected in (("missing","open installed fixture proteus-lab-aggregate-sorted"),("wrong-digest","digest mismatch for installed fixture proteus-lab-aggregate-sorted")):
   package=r/test;package.mkdir(mode=0o700)
   lab=package/"host"
   os.link(host,lab)
   os.link(fold,package/"proteus-lab-aggregate-fold")
   if test=="wrong-digest":os.link(fold,package/"proteus-lab-aggregate-sorted")
   for kind in ("sqlite","jsonl"):
    root=r/(test+"-"+kind);root.mkdir(mode=0o700)
    base=[str(lab),"--root",str(root),"--store-worker",str(store),"--store-format",kind+"-execution-log"]
    common=["--source","selector-control","--event","new"]
    def call(args):
     return subprocess.run(base+args,cwd=r,env={"PATH":"/usr/bin:/bin","HOME":str(r)},capture_output=True,text=True,timeout=10)
    denied=call(["run",*common,"--implementation","sorted","--values=5,-4,10,0","--emit-admission"])
    assert denied.returncode!=0 and expected in denied.stderr,denied.stderr
    assert json.loads(denied.stdout)["kind"]=="admitted","no accepted receipt"
    files=[p for p in root.rglob("*") if p.name in {"records.jsonl","records.sqlite","records.sqlite3"}]
    assert len(files)==1, [p.name for p in root.rglob("*")]
    original=sha(files[0])
    for verb,args in (("show",[]),("run",["--implementation","fold","--values=5,-4,10,0"])):
     read=call([verb,*common,*args])
     assert read.returncode!=0 and not read.stdout and "outcome unconfirmed; no retry" in read.stderr,read.stderr
    assert sha(files[0])==original
    outcome.setdefault(kind,{})[test]={"no_fallback_or_result":True,"h1_unconfirmed_after_retry":True}
 print(json.dumps(outcome,indent=2,sort_keys=True))
if __name__=="__main__":main()
