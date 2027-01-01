#!/usr/bin/env python3
"""Fail closed unless a real Core's instrumented cold route used these owners."""
import argparse,json,sys
from pathlib import Path

def gate(case, admission, rows):
    if (admission.get("case") != case or admission.get("snapshot_admitted") is not True
        or not 0 < admission["encoded_state_bytes"] < 32*1024**2
        or admission["encoded_limit_bytes"] != 32*1024**2):
        raise ValueError("storage did not admit exact positively bounded fixture")
    canon, users, payload={
        "mixed6": (144,48,6*1024**2),"mixed16":(384,128,16*1024**2),
        "short":(384,0,0),"plain16":(256,0,0),
    }[case]
    if admission["canonical_rows"] != canon: raise ValueError("wrong fixture cardinality")
    phases=[(n,r.get("phase"),r.get("counts",{})) for n,r in enumerate(rows)]
    admitted=[n for n,k,c in phases if k=="storage.display.validated_response" and c.get("canonical_rows")==canon]
    for n,k,c in phases:
        if (k=="startup.display.mixed_witness" and admitted and min(admitted)<n
            and c.get("paged")==1 and c.get("canonical_rows")==canon and c.get("display_rows")==canon
            and c.get("mixed")==int(users>0) and c.get("shared_rows")==users and c.get("shared_bytes")==payload):
            return {"case":case,"native_core_cold_path_match":True,"canonical_rows":canon,
                    "shared_rows":users,"shared_bytes":payload,"is_performance_measurement":False}
    raise ValueError("no complete storage-projection → paged Core/transcript witness; do not credit this run")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trace",type=Path,required=True);p.add_argument("--admission",type=Path,required=True)
    p.add_argument("--case",choices=["mixed6","mixed16","short","plain16"],required=True)
    p.add_argument("--pid",type=int,required=True,help="actual candidate Core PID in this one fresh cold launch")
    a=p.parse_args()
    data=[json.loads(l) for l in a.trace.open() if l.strip()]
    print(json.dumps(gate(a.case,json.loads(a.admission.read_text()),[r for r in data if r.get("pid")==a.pid])))
