"""Trace internal prefix boundaries and node identity on ephemeral source trees."""
import json
import sys
from pathlib import Path

assert len(sys.argv)==6, "ARCH148_report minimal stack corrected_minimal corrected_stack"
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from routing_probe import check

old,old_stack,new,new_stack=(check(path) for path in sys.argv[2:])
assert old==old_stack and new==new_stack
changes=[]
for x,y in zip(old.splitlines(),new.splitlines(),strict=True):
    if x==y: continue
    a,b=json.loads(x),json.loads(y)
    assert a[:2]==b[:2]
    changes.append((a[0]+1,a[1]+1))
    print(changes[-1],"parsed",a[2],b[2],"sections",a[8],b[8])
assert changes==[(i,10) for i in (7,8,13,14,25,26,31,32,43,44,49,50)]
