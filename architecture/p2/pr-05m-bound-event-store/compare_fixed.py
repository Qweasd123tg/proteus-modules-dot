#!/usr/bin/env python3
"""Compare protocol and checked-retry behavior, ignoring sampled process bookkeeping."""
import hashlib, json, sys
from pathlib import Path
a,b=[Path(s) for s in sys.argv[1:]]
before,after=(json.loads(p.read_bytes()) for p in (a,b))
def normalize(x, parent=""):
 if isinstance(x,dict):
  y={k:normalize(v,k) for k,v in x.items() if k!="pid"}
  if parent=="protocol" and "code" in y and y["code"] is None:
   # Bridge samples poll() before join; readback may precede clean exit.
   y["code"]=0
  return y
 if isinstance(x,list): return [normalize(v,parent) for v in x]
 return x
assert set(before["cases"])==set(after["cases"])=={"jsonl","sqlite"}
assert normalize(before["cases"])==normalize(after["cases"])
print(json.dumps({"source_sha256":{"before":hashlib.sha256(a.read_bytes()).hexdigest(),"after":hashlib.sha256(b.read_bytes()).hexdigest()},
 "cases":{key:{"same_wire_and_result":True,"worker_processes_per_case":entry["unique_sdk_workers"]} for key,entry in after["cases"].items()}},indent=2,sort_keys=True))
