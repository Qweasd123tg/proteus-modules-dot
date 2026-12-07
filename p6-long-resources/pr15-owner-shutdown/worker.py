"""Fixed local policy and Workflow for detached child lifetime, never a real model."""
import json
import os
from pathlib import Path
import time
import uuid

from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

CALLS = {
    "fixture start": ("spawn_agent", {"task_name": "peer", "agent_type": "alpha", "message": "hold peer"}),
    "fixture list": ("list_agents", {}),
    "fixture wait": ("wait_agent", {"timeout_ms": 3500}),
}


def init(p):
    r, = p["exports"]
    keys = ("slot", "module_id", "contract_version", "composition")
    identity = tuple(r[k] for k in keys)
    if identity not in {
        ("workflow", "owner", "v23", "select_one"), ("workflow", "leaf", "v23", "select_one"),
        ("policy", "fixture_closed", "v2", "select_one"),
    } or r["module_config"] != {}:
        raise ProtocolError("unexpected fixture export")
    return {"protocol_version": PROTOCOL_VERSION, "component_id": p["component_id"],
            "exports": [{k: r[k] for k in keys} | {"module_features": [], "config_schema": None}]}


def marker(wd, name, identity):
    path = wd / name
    new = path.with_suffix(".tmp")
    new.write_text(json.dumps(identity), encoding="utf8")
    new.replace(path)


def invoke(c, method, p):
    mode = c.export["module_id"]
    if mode == "fixture_closed":
        if method == "evaluate_visibility":
            return {"result": "Allow"}
        if method != "evaluate":
            raise ProtocolError("expected evaluate")
        call = p["call"]
        admitted = (call["name"], call["args"]) in CALLS.values() and not p["granted_permissions"]
        return {"result": "Allow" if admitted else {"Deny": {"reason": "outside closed witness"}}}
    if method != "run":
        raise ProtocolError("expected Workflow.run")
    task = p["task"]
    wd = Path(task["cwd"])
    if mode == "leaf" and task["text"] == "hold peer":
        ident = {"workflow_pid": os.getpid(), "child_core_pid": os.getppid()}
        c.on_cancel(lambda: marker(wd, "cooperative_cancel", ident))
        marker(wd, "entered", ident)
        deadline = time.monotonic() + 20
        while not (wd / "release").is_file():
            c.ensure_active()
            if time.monotonic() > deadline:
                raise ProtocolError("closed fixture timed out")
            time.sleep(.01)
        marker(wd, "completed", ident)
        text = "finished after explicit release"
    elif mode == "owner" and task["text"] in CALLS:
        name, args = CALLS[task["text"]]
        call = {"id": str(uuid.uuid4()), "name": name, "surface": "function", "raw_arguments": None, "args": args}
        result = c.host_call("host.tools.execute", {"task": task, "call": call})
        if not result["ok"] or result["call_id"] != call["id"]:
            raise ProtocolError(f"fixture tool failed: {result.get('error')}")
        text = result["output"]
    else:
        raise ProtocolError("unexpected fixture task")
    output = {"text": text, "metadata": None}
    c.host_call("host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    msg = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None, "name": None,
           "tool_call_id": None, "metadata": None,
           "parts": [{"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
                      "payload": {"Text": {"text": text}}}]}
    return {"status": "success", "result": {"output": output, "new_messages": [msg],
                                            "history_replacement": None, "compactions": []}}


if __name__ == "__main__":
    run_component(init, invoke)
