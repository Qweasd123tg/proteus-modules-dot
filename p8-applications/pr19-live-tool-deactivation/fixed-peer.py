import json
import os
from pathlib import Path
import sys
import time
import uuid

# Replaced with fixed local constants by the test driver, not request inputs.
ROLE = "__ROLE__"
ROOT = Path("__FIXTURE_ROOT__")
sys.path.insert(0, str(ROOT))
from component_runtime import PROTOCOL_VERSION, ProtocolError, HostError, run_component

SLOT = "tool" if ROLE == "A" else ROLE
ID, VERSION, COMPOSITION = {
    "tool": ("example.live_probe", "v7", "ordered_many"),
    "workflow": ("live_fixture", "v23", "select_one"),
    "policy": ("live_read_only", "v2", "select_one"),
}[SLOT]
TOOL = "p19_live_probe"

def initialize(params):
    (export,) = params["exports"]
    assert (export["slot"], export["module_id"], export["contract_version"], export["composition"]) == (SLOT, ID, VERSION, COMPOSITION)
    return {"protocol_version": PROTOCOL_VERSION, "component_id": params["component_id"],
            "exports": [{key: export[key] for key in ("slot","module_id","contract_version","composition")}
                        | {"module_features": [], "config_schema": None}]}

def invoke(context, method, params):
    if SLOT == "policy":
        assert method in ("evaluate", "evaluate_visibility")
        requested = params.get("call") or params.get("tool_spec")
        return {"result": "Allow" if requested["name"] == TOOL else {"Deny":{"reason":"only the fixed test probe is admitted"}}}
    if SLOT == "tool":
        if method == "list":
            with (ROOT/"discoveries").open("a") as mark:
                mark.write(f"{os.getpid()}\n")
            return {"result":[{"spec": {
                "name":TOOL, "description":"Fixed synthetic read-only probe",
                "input_schema":{"type":"object","properties":{},"additionalProperties":False},
                "surface":{"kind":"function","strict":False,"output_schema":None},
                "safety":"ReadOnly","supports_parallel_tool_calls":True,"timeout_ms":20000,
                "metadata":{"fixture":True}}, "model_visible":True,"user_command":None}]}
        assert method == "invoke" and params["call"]["name"] == TOOL and params["call"]["args"] == {}
        pid = os.getpid()
        if ROLE == "A":
            with (ROOT/"invocations").open("a") as mark:
                mark.write(f"{pid}\n")
            with (ROOT/"A-entered").open("x") as mark:
                mark.write(str(pid))
            deadline = time.monotonic()+17
            while not (ROOT/"A-release").exists():
                if context.is_cancelled() or time.monotonic() >= deadline:
                    raise ProtocolError("fixture latch expired")
                time.sleep(.01)
        answer = {"version": ROLE, "pid": pid}
        return {"result":{"call_id":params["call"]["id"],"ok":True,
                          "output":json.dumps(answer),"content":[],"error":None,"metadata":None}}
    assert method == "run" and params["task"]["text"] == "fixed P19 probe"
    task = params["task"]
    call = {"id":str(uuid.uuid4()),"name":TOOL,"surface":"function","raw_arguments":None,"args":{}}
    try:
        result, = context.host_call("host.tools.execute_batch", {"task":task,"calls":[call]})
    except HostError as error:
        value = {"denied":str(error)}
    else:
        value = json.loads(result["output"]) if result["ok"] else {"denied":result["error"]}
    text = "P19 "+json.dumps(value)
    output = {"text":text,"metadata":None}
    context.host_call("host.events.emit", {"event":{"TurnFinished":{"output":output}}})
    message = {"id":str(uuid.uuid4()),"role":"Assistant","phase":None,
               "parts":[{"part_id":str(uuid.uuid4()),"provenance":"model","scope":"conversation",
                         "payload":{"Text":{"text":text}}}],"name":None,"tool_call_id":None,"metadata":None}
    return {"status":"success","result":{"output":output,"new_messages":[message],
                                         "history_replacement":None,"compactions":[]}}

run_component(initialize, invoke)
