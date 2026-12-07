"""Only the synthetic peer holds after its parent turn finishes; write only test sentinels in the temporary cwd."""
import json
import os
import time
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "examples/modules"))
from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

FIXTURE_ARGS = {"a": "fixture spawn a", "b": "fixture spawn b"}


def emit_marker(task, name, value):
    path = Path(task["cwd"], name)
    temporary = path.with_suffix(path.suffix + ".new")
    temporary.write_text(json.dumps(value), encoding="utf-8")
    temporary.replace(path)


def hold(context, task, slot, side):
    label = f"{side}-{slot}"
    marker = {"worker_pid": os.getpid(), "core_pid": os.getppid()}
    context.on_cancel(lambda: emit_marker(task, label + ".cancelled", marker))
    emit_marker(task, label + ".started", marker)
    end = time.monotonic() + 25
    while time.monotonic() < end:
        context.ensure_active()
        if slot == "b" and Path(task["cwd"], "release-b").exists():
            return "B completed normally"
        time.sleep(.01)
    raise ProtocolError("closed hold exceeded its test deadline")


def call_tool(context, task, name, args):
    call = {"id": str(uuid.uuid4()), "name": name, "surface": "function",
            "raw_arguments": None, "args": args}
    result = context.host_call("host.tools.execute", {"task": task, "call": call})
    if result["call_id"] != call["id"] or not result["ok"]:
        raise ProtocolError("fixture tool failed: " + str(result.get("error")))
    return result["output"]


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
    side = context.export["module_id"]
    if side == "leaf":
        slot = {"fixture leaf a": "a", "fixture leaf b": "b"}[task["text"]]
        text = hold(context, task, slot, side)
    elif task["text"] in {"fixture wait", "fixture poll", "fixture list", "fixture interrupt"}:
        operation, args = {
            "fixture wait": ("wait_agent", {"timeout_ms": 3500}),
            "fixture poll": ("wait_agent", {"timeout_ms": 0}),
            "fixture list": ("list_agents", {}),
            "fixture interrupt": ("interrupt_agent", {"target": "/root/probe"}),
        }[task["text"]]
        text = call_tool(context, task, operation, args)
    else:
        slot = {text: key for key, text in FIXTURE_ARGS.items()}[task["text"]]
        text = call_tool(context, task, "spawn_agent", {
            "task_name": "probe", "agent_type": "leaf", "message": f"fixture leaf {slot}",
        })
    output = {"text": text, "metadata": None}
    context.host_call("host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None,
               "parts": [{"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
                          "payload": {"Text": {"text": text}}}],
               "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": output, "new_messages": [message],
                                            "history_replacement": None, "compactions": []}}


run_component(initialize, invoke)
