"""P7 fixture: one real three-call task batch with finite local latches."""
import json
import os
import sys
import time
import uuid
from pathlib import Path

from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

TASKS = {"A": 3, "B": 7, "C": 11}
STRATEGIES = {
    "eligible": ("safe", "safe", "safe"),
    "mixed": ("safe", "writer_dummy", "safe"),
}
CONFIG = None
IDENTITY = None


def marker(cwd, name, row):
    path = Path(cwd, name + ".json")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(row), encoding="utf-8")
    temporary.replace(path)


def wait_markers(cwd, names, seconds):
    paths = [Path(cwd, name + ".json") for name in names]
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if all(path.is_file() for path in paths):
            return True
        time.sleep(.01)
    return False

def field(key, choices):
    return {"key": key, "title": key, "description": "Private witness setting.",
            "value": {"type": "enum", "options": [
                {"value": value, "title": value} for value in choices]},
            "default": None, "required": True, "advanced": False, "unit": None}


def initialize(params):
    global CONFIG, IDENTITY
    if params["protocol_version"] != PROTOCOL_VERSION or len(params["exports"]) != 1:
        raise ProtocolError("expected exactly one private fixture export")
    raw, = params["exports"]
    identity = tuple(raw[key] for key in
                     ("slot", "module_id", "contract_version", "composition"))
    bindings = {
        ("workflow", "choice", "v23", "select_one"): ("strategy", STRATEGIES),
        ("workflow", "leaf", "v23", "select_one"): ("label", ("safe", "writer_dummy")),
        ("policy", "choice_gate", "v2", "select_one"): None,
    }
    if identity not in bindings:
        raise ProtocolError("unexpected fixture export")
    spec = bindings[identity]
    config = raw["module_config"]
    if not isinstance(config, dict):
        raise ProtocolError("fixture config must be an object")
    schema = None
    if spec is None:
        if config:
            raise ProtocolError("the fixture gate takes no options")
    else:
        key, choices = spec
        if set(config) != {key} or not isinstance(config[key], str) or config[key] not in choices:
            raise ProtocolError("invalid fixture option")
        schema = {"fields": [field(key, choices)]}
    CONFIG, IDENTITY = dict(config), raw["module_id"]
    return {"protocol_version": PROTOCOL_VERSION, "component_id": params["component_id"],
            "exports": [{key: raw[key] for key in ("slot", "module_id",
                         "contract_version", "composition")}
                        | {"module_features": [], "config_schema": schema}]}


def gate(method, params):
    if method == "evaluate_visibility":
        return {"result": "Allow"}
    if method != "evaluate":
        raise ProtocolError("unexpected policy method")
    call = params["call"]
    args = call["args"]
    shaped = (
        call["name"] == "task"
        and set(args) == {"agent_type", "description", "prompt"}
        and args["agent_type"] in {"safe", "writer_dummy"}
        and args["description"] == "closed batch probe"
        and args["prompt"] in TASKS
    )
    if not shaped:
        return {"result": {"Deny": {"reason": "unexpected call in closed batch probe"}}}
    # Exclusive creation detects duplicate authorization of an individual request.
    with Path(params["cwd"], "gate-" + args["prompt"] + ".json").open("x", encoding="utf-8") as f:
        json.dump({"task": args["prompt"], "role": args["agent_type"],
                   "grants": params["granted_permissions"]}, f)
    return {"result": "Allow"}


def run_batch(context, task):
    roles = STRATEGIES[CONFIG["strategy"]]
    calls = [{"id": str(uuid.uuid4()), "name": "task", "surface": "function",
              "raw_arguments": None,
              "args": {"agent_type": role, "description": "closed batch probe", "prompt": item}}
             for item, role in zip(TASKS, roles)]
    results = context.host_call("host.tools.execute_batch", {"task": task, "calls": calls})
    if len(results) != 3:
        raise ProtocolError("not a width-three result")
    receipts, instances = [], set()
    for call, result in zip(calls, results):
        item = call["args"]["prompt"]
        expected = f"{item}={TASKS[item]}"
        if (result["call_id"] != call["id"] or result["ok"] is not True
                or result["output"].splitlines()[0] != expected
                or result["metadata"]["status"] != "completed"):
            raise ProtocolError("wrong result/order/receipt")
        instances.add(uuid.UUID(result["metadata"]["child_thread_id"]))
        receipts.append(expected)
    if len(instances) != 3:
        raise ProtocolError("tasks unexpectedly shared a child thread identity")
    return ",".join(receipts)


def invoke(context, method, params):
    if context.export["module_id"] != IDENTITY:
        raise ProtocolError("wrong fixture target")
    if IDENTITY == "choice_gate":
        return gate(method, params)
    if method != "run":
        raise ProtocolError("only workflow.run")
    task = params["task"]
    if IDENTITY == "leaf":
        item = task["text"]
        if item not in TASKS:
            raise ProtocolError("unexpected fresh leaf task")
        cwd = task["cwd"]
        label = CONFIG["label"]
        entry = {"item": item, "role": label, "core_pid": os.getppid(),
                 "t_ns": time.monotonic_ns()}
        marker(cwd, f"start-{item}", entry)
        if item == "A":
            # Other peers cannot finish before A releases the latch. Observing
            # both start markers here establishes overlap inside actual workers.
            observed = wait_markers(cwd, ("start-B", "start-C"), 5)
            marker(cwd, "released-A", {"both_entered": observed, "t_ns": time.monotonic_ns()})
        else:
            if not wait_markers(cwd, ("released-A",), 9):
                raise ProtocolError("A latch did not release")
            if item == "B":
                # Makes accidental concurrency inside a partly-parallel mixed group visible.
                wait_markers(cwd, ("start-C",), 2)
        marker(cwd, f"finish-{item}", entry | {"t_ns": time.monotonic_ns()})
        text = f"{item}={TASKS[item]}"
    elif IDENTITY == "choice" and task["text"] == "run closed role batch":
        text = run_batch(context, task)
    else:
        raise ProtocolError("unexpected fixture request")
    output = {"text": text, "metadata": None}
    context.host_call("host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None,
               "parts": [{"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
                          "payload": {"Text": {"text": text}}}],
               "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": output, "new_messages": [message],
                                            "history_replacement": None, "compactions": []}}


if __name__ == "__main__":
    run_component(initialize, invoke)
