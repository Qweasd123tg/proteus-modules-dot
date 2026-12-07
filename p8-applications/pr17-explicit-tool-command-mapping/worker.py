"""Synthetic Tool/v7 worker: one declared application command, two tool specs."""
import json
from pathlib import Path

from component_runtime import PROTOCOL_VERSION, run_component

HERE = Path(__file__).resolve().parent
COMMAND = {"name":"fixture-add","description":"Add fixed fixture numbers","arguments":"[ARGS]"}

def identity(params):
    export, = params["exports"]
    assert (export["slot"], export["module_id"], export["contract_version"],
            export["composition"]) == ("tool","command_fixture","v7","ordered_many"), export
    keys = ("slot","module_id","contract_version","composition")
    return {"protocol_version":PROTOCOL_VERSION,"component_id":params["component_id"],
            "exports":[{key:export[key] for key in keys}|{"module_features":[],"config_schema":None}]}

def tool(name, command):
    return {"spec":{"name":name,"description":"Synthetic local test",
            "input_schema":{"type":"object","properties":{"arguments":{"type":"string"}},
                            "required":["arguments"],"additionalProperties":False},
            "surface":{"kind":"function","strict":False,"output_schema":None},
            "safety":"ReadOnly","supports_parallel_tool_calls":False,"timeout_ms":1000,"metadata":None},
            "model_visible":False,"user_command":command}

def invoke(_peer, method, params):
    if method == "list":
        return {"result":[tool("fixture-add-tool",COMMAND), tool("fixture-other-tool",None)]}
    assert method == "invoke", method
    call = params["call"]
    with (HERE/"invocations.jsonl").open("a") as stream:
        stream.write(json.dumps({"name":call["name"],"args":call["args"],
                                 "agent":params["attribution"]["agent"]})+"\n")
    assert call["name"] == "fixture-add-tool" and call["args"] == {"arguments":"one two three"}, call
    assert params["attribution"]["agent"] is None
    return {"result":{"call_id":call["id"],"ok":True,"output":str(sum((1,2,3))),
                      "content":[],"error":None,"metadata":None}}

run_component(identity,invoke)
