"""Fixed local Workflow accepting three canned texts; no model, tools or context."""
from pathlib import Path
import time
import uuid
from component_runtime import PROTOCOL_VERSION, run_component

def initialize(params):
    raw,=params["exports"]
    assert (raw["slot"],raw["module_id"],raw["contract_version"],raw["composition"]) == ("workflow","state_fixture","v23","select_one")
    export={k:raw[k] for k in ("slot","module_id","contract_version","composition")}
    return {"protocol_version":PROTOCOL_VERSION,"component_id":params["component_id"],
            "exports":[export|{"module_features":[],"config_schema":None}]}

def invoke(peer,method,p):
    assert method=="run"
    tag=p["task"]["text"]
    assert tag in ("fixture old", "fixture new", "fixture muted")
    if tag=="fixture old":
        base=Path(__file__).parent
        (base/"entered").touch(exist_ok=False)
        until=time.monotonic()+20
        while not (base/"release").exists():
            assert time.monotonic()<until,"fixture barrier timeout"
            time.sleep(.02)
    out={"text":"synthetic accepted answer","metadata":None}
    peer.host_call("host.events.emit",{"event":{"TurnFinished":{"output":out}}})
    msg={"id":str(uuid.uuid4()),"role":"Assistant","phase":None,"parts":[{
      "part_id":str(uuid.uuid4()),"provenance":"model","scope":"conversation",
      "payload":{"Text":{"text":out["text"]}}}],"name":None,"tool_call_id":None,"metadata":None}
    return {"status":"success","result":{"output":out,"new_messages":[msg],"history_replacement":None,"compactions":[]}}

run_component(initialize,invoke)
