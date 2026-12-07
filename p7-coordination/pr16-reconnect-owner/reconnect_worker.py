"""Closed synthetic Workflow exports. No real providers, shell, or writable tools."""
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "examples/modules"))
from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

LEAF_RESULT = "closed peer result 4713"
COMMANDS = {
    "fixture spawn": ("spawn_agent", {
        "task_name": "probe", "agent_type": "leaf", "message": "fixture leaf",
    }),
    "fixture list": ("list_agents", {}),
    "fixture wait": ("wait_agent", {"timeout_ms": 0}),
}


def initialize(params):
    exports = params["exports"]
    if len(exports) != 1:
        raise ProtocolError("exactly one reconnect fixture export")
    raw, = exports
    if (raw["slot"], raw["contract_version"], raw["composition"]) != (
        "workflow", "v23", "select_one",
    ) or raw["module_id"] not in {"driver", "leaf"}:
        raise ProtocolError("unexpected workflow export")
    return {
        "protocol_version": PROTOCOL_VERSION,
        "component_id": params["component_id"],
        "exports": [{key: raw[key] for key in ("slot", "module_id", "contract_version",
                                              "composition")}
                    | {"module_features": [], "config_schema": None}],
    }


def invoke(context, method, params):
    if method != "run":
        raise ProtocolError("only Workflow.run")
    task = params["task"]
    if context.export["module_id"] == "leaf":
        if task["text"] != "fixture leaf":
            raise ProtocolError("unexpected synthetic task")
        text = LEAF_RESULT
    else:
        name, args = COMMANDS[task["text"]]
        call = {"id": str(uuid.uuid4()), "name": name, "surface": "function",
                "raw_arguments": None, "args": args}
        result = context.host_call("host.tools.execute", {"task": task, "call": call})
        if result["call_id"] != call["id"] or not result["ok"]:
            raise ProtocolError("fixture tool failed: " + str(result.get("error")))
        # No cached answer: the actual application response carries the tool output.
        text = result["output"]
    output = {"text": text, "metadata": None}
    context.host_call("host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None,
               "parts": [{"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
                          "payload": {"Text": {"text": text}}}],
               "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": output, "new_messages": [message],
                                            "history_replacement": None, "compactions": []}}


run_component(initialize, invoke)
