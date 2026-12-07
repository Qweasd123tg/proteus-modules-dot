"""Common request and output shape, no scheduling strategy."""
import json
from pathlib import Path
import uuid
from component_runtime import PROTOCOL_VERSION
from worker import make

def initialize(p, name):
    r,=p["exports"]
    keys=("slot","module_id","contract_version","composition")
    assert tuple(r[k] for k in keys)==("workflow",name,"v23","select_one")
    assert r["module_config"]=={}
    return {"protocol_version":PROTOCOL_VERSION,"component_id":p["component_id"],
            "exports":[{k:r[k] for k in keys}|{"module_features":[],"config_schema":None}]}

def denied(c,t):
    call=make("forbidden")
    r=c.host_call("host.tools.execute",{"task":t,"call":call})
    assert not r["ok"] and r["call_id"]==call["id"],r

def finish(c,t,calls,rows):
    assert [x["call_id"] for x in rows]==[x["id"] for x in calls]
    out=[]
    for x,r in zip(calls,rows,strict=True):
        msg="done "+x["args"]["prompt"]
        assert r["ok"] and r["metadata"]["status"]=="completed" and r["output"].splitlines()[0]==msg
        out.append(msg)
    text="; ".join(out)
    (Path(t["cwd"])/"results.json").write_text(json.dumps({"texts":out,"ids":[x["id"] for x in calls]}))
    result={"text":text,"metadata":None}
    c.host_call("host.events.emit",{"event":{"TurnFinished":{"output":result}}})
    msg={"id":str(uuid.uuid4()),"role":"Assistant","phase":None,"call_id":None,"metadata":None,
         "parts":[{"part_id":str(uuid.uuid4()),"provenance":"model","scope":"conversation",
                    "payload":{"Text":{"text":text}}}]}
    msg["tool_call_id"]=msg.pop("call_id")
    return {"status":"success","result":{"output":result,"new_messages":[msg],
                  "history_replacement":None,"compactions":[]}}
