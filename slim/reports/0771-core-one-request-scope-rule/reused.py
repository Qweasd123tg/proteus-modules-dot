"""Run existing native stdio oracles on exact current source slices."""
import runpy
from pathlib import Path
import sys

root=Path(sys.argv[1]).resolve()
mode=sys.argv[2]
if mode=="suffix":
    helper=runpy.run_path("../arch158-core/probe.py")
    helper["suite"](root,"native")
elif mode=="workflow":
    helper=runpy.run_path("../arch159-core/probe.py")
    fn=helper["main"]
    # Include a mixed-scope message and a conversation message named context.
    # Neither is request-only, and neither may repeat at checkpoint adoption.
    baseline=fn.__globals__["HISTORY"]
    fn.__globals__["HISTORY"]=[
        {"id":"mixed-prior","role":"User","name":"context","parts":[
            {"scope":"request","payload":{"Text":{"text":"ordinary working context"}}},
            {"scope":"conversation","payload":{"Text":{"text":"retained conversation"}}},
        ]},
        {"id":"not-context","role":"User","name":"context","parts":[
            {"scope":"conversation","payload":{"Text":{"text":"not request-only"}}},
        ]},
        {"id":"empty-user","role":"User","name":"context","parts":[]},
        *baseline,
    ]
    fn(root)
else:
    raise SystemExit("unknown source-controlled fixture")
