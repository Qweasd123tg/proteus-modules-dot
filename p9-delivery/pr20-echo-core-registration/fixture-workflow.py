"""Deterministic workflow fixture for the configured external counter."""
import uuid
from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

ACTIONS = {"call portable echo": ("echo", {"text": "world"})}

def initialize(params):
    exports = []
    for raw in params["exports"]:
        if (raw["slot"], raw["contract_version"], raw["composition"], raw["module_id"]) != (
            "workflow", "v23", "select_one", "state_fixture"
        ):
            raise ProtocolError("unexpected state fixture binding")
        exports.append({key: raw[key] for key in (
            "slot", "module_id", "contract_version", "composition"
        )} | {"module_features": [], "config_schema": None})
    return {"protocol_version": PROTOCOL_VERSION, "component_id": params["component_id"], "exports": exports}

def invoke(context, method, params):
    task = params["task"]
    pair = ACTIONS.get(task["text"])
    if method != "run" or pair is None:
        raise ProtocolError("only closed state fixture calls")
    name, args = pair
    call = {"id": str(uuid.uuid4()), "name": name, "surface": "function",
            "raw_arguments": None, "args": args}
    result, = context.host_call("host.tools.execute_batch", {"task": task, "calls": [call]})
    if not result["ok"] or result["output"] != "hello: world" or result["call_id"] != call["id"]:
        raise ProtocolError("echo did not return its native result")
    text = "PACKAGED ECHO " + result["output"]
    output = {"text": text, "metadata": None}
    context.host_call("host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None,
               "parts": [{"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
                          "payload": {"Text": {"text": text}}}],
               "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": output, "new_messages": [message],
                                            "history_replacement": None, "compactions": []}}

run_component(initialize, invoke)
