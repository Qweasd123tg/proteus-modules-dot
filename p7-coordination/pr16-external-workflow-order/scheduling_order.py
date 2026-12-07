"""Two external ordering bindings and a closed, deterministic leaf for native peer tests."""
import json
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "examples/modules"))
from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component


ORDERS = {"ab": ("A", "B"), "ba": ("B", "A")}
LEAF = {"A": 3, "B": 7}


def initialize(params):
    exports = []
    for raw in params["exports"]:
        if (raw["slot"], raw["contract_version"], raw["composition"]) != (
            "workflow", "v23", "select_one"
        ) or raw["module_id"] not in {*ORDERS, "leaf"}:
            raise ProtocolError("unexpected scheduling fixture binding")
        exports.append({key: raw[key] for key in (
            "slot", "module_id", "contract_version", "composition"
        )} | {"module_features": [], "config_schema": None})
    return {"protocol_version": PROTOCOL_VERSION, "component_id": params["component_id"],
            "exports": exports}


def invoke(context, method, params):
    binding = context.export["module_id"]
    task = params["task"]
    if method != "run":
        raise ProtocolError("only workflow.run")
    if binding == "leaf":
        key = task["text"]
        if key not in LEAF:
            raise ProtocolError("unknown synthetic task")
        # Independent of the ordering binding: the leaf logs actual entry, not dispatch intent.
        with Path(task["cwd"], "fixture-order.jsonl").open("a", encoding="utf-8") as log:
            print(json.dumps({"key": key, "core_pid": os.getppid()}), file=log)
        text = f"{key}={LEAF[key]}"
    elif task["text"] == "run closed pair" and binding in ORDERS:
        rows = {}
        for key in ORDERS[binding]:
            call = {"id": str(uuid.uuid4()), "name": "task", "surface": "function",
                    "raw_arguments": None, "args": {
                        "agent_type": "leaf", "description": "closed order probe", "prompt": key,
                    }}
            result, = context.host_call("host.tools.execute_batch", {"task": task, "calls": [call]})
            if not result["ok"]:
                raise ProtocolError("leaf call failed")
            # task appends an optional host-assigned task ID after the first line.
            receipt = result["output"].splitlines()[0]
            if receipt != f"{key}={LEAF[key]}":
                raise ProtocolError("wrong child response")
            rows[key] = receipt
        text = ",".join(rows[key] for key in sorted(rows))
    else:
        raise ProtocolError("unexpected scheduling request")
    output = {"text": text, "metadata": None}
    context.host_call("host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None,
               "parts": [{"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
                          "payload": {"Text": {"text": text}}}],
               "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": output, "new_messages": [message],
                                            "history_replacement": None, "compactions": []}}


run_component(initialize, invoke)
