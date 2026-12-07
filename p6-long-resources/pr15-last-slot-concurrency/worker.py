"""Closed fixed two-contender workload. No user data, external services or model calls."""
import json, os, time, uuid
from pathlib import Path
from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

CAP = "too many concurrent subagent children (max_parallel 1)"
LABELS = ("amber", "blue")
def require(ok, msg):
    if not ok: raise ProtocolError(msg)

def init(p):
    r, = p["exports"]
    keys = ("slot","module_id","contract_version","composition")
    require((tuple(r[k] for k in keys) in {("workflow","parent","v23","select_one"),
            ("workflow","leaf","v23","select_one"),("policy","closed","v2","select_one")}
            and r["module_config"] == {}), "unknown export")
    return {"protocol_version":PROTOCOL_VERSION,"component_id":p["component_id"],
            "exports":[{k:r[k] for k in keys}|{"module_features":[],"config_schema":None}]}

def row(path, value):
    with path.open("a",encoding="utf8") as f: print(json.dumps(value),file=f)
def make(label):
    return {"id":str(uuid.uuid4()), "name":"task","surface":"function","raw_arguments":None,
            "args":{"agent_type":"alpha","description":"fixed local slot check","prompt":label}}

def invoke(c,method,p):
    side = c.export["module_id"]
    if side == "closed":
        if method == "evaluate_visibility": return {"result":"Allow"}
        require(method == "evaluate","unexpected policy method")
        call=p["call"]; label=call["args"].get("prompt")
        allowed=(label in LABELS and call["name"]=="task" and call["args"]==make(label)["args"]
                 and not p["granted_permissions"])
        if allowed: row(Path(p["cwd"],"decisions.jsonl"),{"id":call["id"],"label":label})
        return {"result":"Allow" if allowed else {"Deny":{"reason":"outside fixed fixture"}}}
    require(method=="run","not a workflow run")
    t=p["task"]; wd=Path(t["cwd"])
    if side=="leaf":
        label=t["text"]; require(label in LABELS,"bad leaf")
        row(wd/"entered.jsonl",{"label":label,"core_pid":os.getppid()})
        # Keep the sole accepted child live until the independent observer has seen the refusal.
        end=time.monotonic()+13
        while not (wd/"release").is_file():
            if time.monotonic()>end: raise ProtocolError("observer did not release winner")
            time.sleep(.01)
        text="done "+label
    elif side=="parent":
        require(t["text"]=="run quota witness","bad parent input")
        calls=[make(x) for x in LABELS]
        result=c.host_call("host.tools.execute_batch",{"task":t,"calls":calls})
        require([r["call_id"] for r in result]==[x["id"] for x in calls],"uncorrelated batch")
        good,=[i for i,r in enumerate(result) if r["ok"]]
        bad,=[i for i,r in enumerate(result) if not r["ok"]]
        require(CAP in str(result[bad]["error"]), "wrong refusal: "+str(result[bad]["error"]))
        require(result[good]["metadata"]["status"]=="completed" and result[good]["output"].splitlines()[0]=="done "+LABELS[good],"winner")
        retry=make(LABELS[bad])
        again,=c.host_call("host.tools.execute_batch",{"task":t,"calls":[retry]})
        require(again["call_id"]==retry["id"] and again["ok"] and again["metadata"]["status"]=="completed" and again["output"].splitlines()[0]=="done "+LABELS[bad],"retry failed")
        row(wd/"outcome.jsonl",{"initial_ids":[v["id"] for v in calls],"winner":LABELS[good],"loser":LABELS[bad],
             "refused_id":result[bad]["call_id"],"retry_id":retry["id"],"refusal":result[bad]["error"]})
        text="P6 slot witness passed"
    else: raise ProtocolError("unexpected identity")
    output={"text":text,"metadata":None}
    c.host_call("host.events.emit", {"event":{"TurnFinished":{"output":output}}})
    msg={"id":str(uuid.uuid4()),"role":"Assistant","phase":None,"name":None,"tool_call_id":None,"metadata":None,
         "parts":[{"part_id":str(uuid.uuid4()),"provenance":"model","scope":"conversation","payload":{"Text":{"text":text}}}]}
    return {"status":"success","result":{"output":output,"new_messages":[msg],"history_replacement":None,"compactions":[]}}

if __name__=="__main__": run_component(init,invoke)
