#!/usr/bin/env python3
"""Native happy-path typed SDK parity on two separately built fixture workers."""
import hashlib,json,random,subprocess,sys,select
from pathlib import Path
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def frame(request_id,method,params):
 return dict(jsonrpc="2.0",id=request_id,method=method,params=params)
def main():
 assert len(sys.argv)==6,"check_workers.py FOLD FOLD_SHA SORTED SORTED_SHA SCRATCH"
 fold=Path(sys.argv[1]).resolve(strict=True); sorted_=Path(sys.argv[3]).resolve(strict=True)
 pins={fold:sys.argv[2],sorted_:sys.argv[4]}
 assert fold!=sorted_ and pins[fold]!=pins[sorted_]
 scratch=Path(sys.argv[5]).resolve(strict=True)
 rng=random.Random(1926)
 corpus=[[0],[-1_000_000,1_000_000],[1_000_000]*64,[-1_000_000]*64,[5,-4,10,0],[0]*64]+[[rng.randint(-1_000_000,1_000_000) for _ in range(n)] for n in range(1,65)]
 worker=dict(slot="calculations",module_id="fixture")
 init=frame("h:1:0","initialize",dict(protocol_version="v3",component_id="local-aggregate",exports=[dict(worker,contract_version="v1",composition="select_one",module_config={},host_features=["typed_sums"])]))
 frames=[init]+[frame(f"h:1:{i}","calculation.aggregate",dict(export=worker,lineage=dict(root_invocation_id=f"h:1:{i}",parent_invocation_id=None,depth=0),params=dict(values=v))) for i,v in enumerate(corpus,1)]
 observed=[]
 for path,want in pins.items():
  assert digest(path)==want
  with subprocess.Popen([str(path)],cwd=scratch,env={"PATH":"","HOME":str(scratch)},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as proc:
   lines=[]
   try:
    for request in frames:
     proc.stdin.write(json.dumps(request)+"\n")
     proc.stdin.flush()
     assert select.select([proc.stdout],[],[],5)[0],"timed out waiting for typed reply"
     lines.append(json.loads(proc.stdout.readline()))
    proc.stdin.close()
    assert proc.wait(timeout=5)==0 and proc.stderr.read()=="" and proc.stdout.read()==""
   finally:
    if proc.poll() is None:
     proc.terminate()
     proc.wait(timeout=5)
  assert [v["id"] for v in lines]==[f["id"] for f in frames] and all("method" not in v and "error" not in v for v in lines)
  assert lines[0]["result"]["exports"][0]["module_features"]==["typed_sums"]
  assert [v["result"] for v in lines[1:]]==[dict(count=len(v),sum=sum(v),min=min(v),max=max(v)) for v in corpus]
  observed.append(lines)
  assert digest(path)==want
 assert observed[0]==observed[1]
 print(json.dumps({"worker_sha256":list(pins.values()),"typed_cases_per_worker":len(corpus),"identical_ordered_responses":True,"host_callbacks":0},indent=2))
if __name__=="__main__":main()
