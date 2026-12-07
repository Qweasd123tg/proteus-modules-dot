"""Closed native HTTP witness. The only tool effect is one exclusive marker in its fixture folder."""
import uuid
from pathlib import Path
from component_runtime import PROTOCOL_VERSION, run_component

ROOT=Path(__file__).resolve().parent
SLOTS={"workflow":("witness","v23","select_one"),"tool":("marker","v7","ordered_many"),"policy":("gate","v2","select_one")}

def initialize(params):
    r,=params["exports"]
    assert (r["module_id"],r["contract_version"],r["composition"])==SLOTS[r["slot"]]
    return {"protocol_version":PROTOCOL_VERSION,"component_id":params["component_id"],
            "exports":[{k:r[k] for k in ("slot","module_id","contract_version","composition")}
                       |{"module_features":[],"config_schema":None}]}

def invoke(peer,method,p):
    slot=peer.export["slot"]
    if slot=="policy":
        if method=="evaluate_visibility":return {"result":"Allow"}
        assert method=="evaluate"
        ok=(p["call"]["name"]=="marker" and p["call"]["args"]=={} and Path(p["cwd"])==ROOT)
        return {"result":"Allow" if ok else {"Deny":{"reason":"fixture gate"}}}
    if slot=="tool":
        if method=="list":
            return {"result":[{"spec":{"name":"marker","description":"Write only the fixed synthetic test marker.",
                       "input_schema":{"type":"object","properties":{},"additionalProperties":False},
                       "surface":{"kind":"function","strict":False,"output_schema":None},"safety":"WritesFiles",
                       "supports_parallel_tool_calls":False,"timeout_ms":3000,"metadata":None},
                       "model_visible":True,"user_command":None}]}
        assert method=="invoke" and p["call"]["name"]=="marker" and p["call"]["args"]=={} and Path(p["cwd"])==ROOT
        with (ROOT/"effect").open("x") as f:f.write("exactly once\n")
        with (ROOT/"markers").open("a") as f:f.write("effect\n")
        return {"result":{"call_id":p["call"]["id"],"ok":True,"output":"written","content":[],"error":None,"metadata":None}}
    assert method=="run" and p["task"]["text"]=="before tool probe"
    call={"id":str(uuid.uuid4()),"name":"marker","surface":"function","raw_arguments":None,"args":{}}
    result,=peer.host_call("host.tools.execute_batch",{"task":p["task"],"calls":[call]})
    assert result["ok"] and result["call_id"]==call["id"] and result["output"]=="written",result
    out={"text":"written","metadata":None}
    peer.host_call("host.events.emit",{"event":{"TurnFinished":{"output":out}}})
    msg={"id":str(uuid.uuid4()),"role":"Assistant","phase":None,"parts":[{
        "part_id":str(uuid.uuid4()),"provenance":"model","scope":"conversation","payload":{"Text":{"text":"written"}}}],
        "name":None,"tool_call_id":None,"metadata":None}
    return {"status":"success","result":{"output":out,"new_messages":[msg],"history_replacement":None,"compactions":[]}}

run_component(initialize,invoke)
