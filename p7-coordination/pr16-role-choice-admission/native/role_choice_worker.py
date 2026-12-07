"""P7 fixture: choose one existing role per fresh task outside Core."""
import json
import os
import sys
import uuid
from pathlib import Path

from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

TASKS = {"A": 3, "B": 7}
# IDs are local, not capability tokens. Policy functions never see calls, paths or roles.
OFFERS = {"A": {0: "alpha", 1: "bravo"}, "B": {0: "bravo", 1: "alpha"}}
CONFIG = None
IDENTITY = None


def choose_first(offer_ids):
    return min(offer_ids)


def choose_last(offer_ids):
    return max(offer_ids)


STRATEGIES = {"align": choose_first, "swap": choose_last}


def checked_role(strategy, offers):
    choice = strategy(tuple(offers))
    if type(choice) is not int or choice not in offers:
        raise ProtocolError("planner did not choose one offered ID")
    return offers[choice]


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
        ("workflow", "leaf", "v23", "select_one"): ("label", ("alpha", "bravo")),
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


def record(cwd, name, row):
    with Path(cwd, name).open("a", encoding="utf-8") as stream:
        print(json.dumps(row), file=stream)


def gate(method, params):
    if method == "evaluate_visibility":
        return {"result": "Allow"}
    if method != "evaluate":
        raise ProtocolError("unexpected policy method")
    call = params["call"]
    args = call["args"]
    accepted_shape = (
        call["name"] == "task"
        and set(args) == {"agent_type", "description", "prompt"}
        and args["agent_type"] in {"alpha", "bravo"}
        and args["description"] == "closed choice probe"
        and args["prompt"] in {*TASKS, "never-run"}
    )
    allow = accepted_shape and args["prompt"] in TASKS
    record(params["cwd"], "fixture-gate.jsonl", {
        "task": args.get("prompt"), "role": args.get("agent_type"), "allow": allow,
        "grants": params["granted_permissions"],
    })
    return {"result": "Allow" if allow else {"Deny": {"reason": "choice gate denied"}}}


def host_call(context, cwd, method, payload):
    record(cwd, "callbacks.jsonl", {"method":method})
    return context.host_call(method, payload)


def execute(context, task, item, role):
    # Fresh, Workflow-owned call. It has not appeared in a model reply or checkpoint.
    call = {"id": str(uuid.uuid4()), "name": "task", "surface": "function",
            "raw_arguments": None, "args": {
                "agent_type": role, "description": "closed choice probe", "prompt": item,
            }}
    result, = host_call(context, task["cwd"], "host.tools.execute_batch", {"task": task, "calls": [call]})
    if result["call_id"] != call["id"]:
        raise ProtocolError("wrong tool result correlation")
    return result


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
        # Read the launched role's fixed child config, not a role echoed in its prompt.
        label = CONFIG["label"]
        record(task["cwd"], "fixture-leaf.jsonl", {
            "task": item, "label": label, "core_pid": os.getppid(),
        })
        text = f"{item}={TASKS[item]}"
    elif IDENTITY == "choice" and task["text"] == "run closed role choice":
        strategy = STRATEGIES[CONFIG["strategy"]]
        receipts = []
        instances = set()
        for item in TASKS:
            role = checked_role(strategy, OFFERS[item])
            result = execute(context, task, item, role)
            expected = f"{item}={TASKS[item]}"
            if (result["ok"] is not True or result["output"].splitlines()[0] != expected
                    or result["metadata"]["status"] != "completed"):
                raise ProtocolError("tool did not report a completed leaf")
            instances.add(uuid.UUID(result["metadata"]["child_thread_id"]))
            receipts.append(expected)
        if len(instances) != len(TASKS):
            raise ProtocolError("fresh tasks shared a child thread")
        denied = execute(context, task, "never-run", "alpha")
        if denied["ok"] is not False or denied.get("error") != "choice gate denied":
            raise ProtocolError("the normal host policy did not deny the control call")
        text = ",".join(receipts) + "; gate=denied"
    else:
        raise ProtocolError("unexpected fixture request")
    output = {"text": text, "metadata": None}
    host_call(context, task["cwd"], "host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None,
               "parts": [{"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
                          "payload": {"Text": {"text": text}}}],
               "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": output, "new_messages": [message],
                                            "history_replacement": None, "compactions": []}}


if __name__ == "__main__":
    run_component(initialize, invoke)
