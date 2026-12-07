"""Synthetic Workflow/v23, Policy/v2 and Tool/v7; no model requests or remote Git."""
import uuid
from pathlib import Path

from component_runtime import PROTOCOL_VERSION, run_component
from git_scope import checkpoint

ROOT = Path(__file__).resolve().parent
TOOL = "fixture_git_checkpoint"
SLOTS = {"workflow": ("witness", "v23", "select_one"), "tool": (TOOL, "v7", "ordered_many"),
         "policy": ("gate", "v2", "select_one")}

def initialize(params):
    r, = params["exports"]
    assert (r["module_id"], r["contract_version"], r["composition"]) == SLOTS[r["slot"]]
    return {"protocol_version": PROTOCOL_VERSION, "component_id": params["component_id"],
            "exports": [{k: r[k] for k in ("slot", "module_id", "contract_version", "composition")}
                        | {"module_features": [], "config_schema": None}]}

def is_exact_call(p):
    return (p["call"]["name"] == TOOL and p["call"]["args"] == {}
            and Path(p["cwd"]) == ROOT / "repo")

def invoke(peer, method, p):
    slot = peer.export["slot"]
    if slot == "policy":
        if method == "evaluate_visibility":
            return {"result": "Allow"}
        assert method == "evaluate"
        allow = is_exact_call(p) and (ROOT / "allow").is_file()
        return {"result": "Allow" if allow else {"Deny": {"reason": "fixture policy denies Git effect"}}}
    if slot == "tool":
        if method == "list":
            return {"result": [{"spec": {"name": TOOL, "description": "Snapshot a fixed synthetic file into a fixed private Git ref.",
                      "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
                      "surface": {"kind": "function", "strict": False, "output_schema": None},
                      "safety": "RunsCommands", "supports_parallel_tool_calls": False, "timeout_ms": 3000,
                      "metadata": None}, "model_visible": False, "user_command": None}]}
        assert method == "invoke" and is_exact_call(p)
        at = p["attribution"]
        agent = at["agent"]
        owner = "/".join(str(uuid.UUID(agent[x])) for x in ("session_id", "thread_id", "turn_id"))
        status, commit, tree = checkpoint(ROOT, owner)
        with (ROOT / "tool-invocations").open("a") as witness:
            witness.write(status + "\n")
        return {"result": {"call_id": p["call"]["id"], "ok": status != "conflict", "output": status, "content": [],
                           "error": "checkpoint ref has a different owner or tree" if status == "conflict" else None,
                           "metadata": {"git_checkpoint": {"status": status, "commit": commit, "tree": tree}}}}
    assert method == "run" and p["task"]["text"] == "checkpoint probe"
    out = {"text": "candidate complete", "metadata": None}
    peer.host_call("host.events.emit", {"event": {"TurnFinished": {"output": out}}})
    msg = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None, "parts": [{
        "part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
        "payload": {"Text": {"text": out["text"]}}}], "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": out, "new_messages": [msg],
                        "history_replacement": None, "compactions": []}}

run_component(initialize, invoke)
