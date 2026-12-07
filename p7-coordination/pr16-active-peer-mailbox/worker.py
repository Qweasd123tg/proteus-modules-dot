"""Synthetic collaboration fixture; fixed inputs and temporary progress files only."""
import json
import os
import time
import uuid
from pathlib import Path

from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component


SEEDS = {"north": "fixture north seed", "south": "fixture south seed"}
NOTES = ["fixture north note one", "fixture north note two"]
DIRECTED_NOTES = [f"[Agent message from /root]\n{note}" for note in NOTES]
SUMMARY = {"north-seed": "north initial done", "north-1": "north first note done",
           "north-2": "north both notes done", "south-seed": "south isolated"}
SUCCESS = "P7 active mailbox witnessed"
TOOLS = {
    "spawn_agent": [{"task_name": name, "agent_type": "alpha", "message": seed}
                    for name, seed in SEEDS.items()],
    "send_message": [{"target": "/root/north", "message": NOTES[0]}],
    "followup_task": [{"target": "/root/north", "message": NOTES[1]}],
    "list_agents": [{}],
    "wait_agent": [{"timeout_ms": 0}],
}


def check(value, message):
    if not value:
        raise ProtocolError(str(message))


def mark(root, name, value):
    p = root / name
    tmp = p.with_suffix(p.suffix + ".new")
    tmp.write_text(json.dumps(value), encoding="utf-8")
    tmp.replace(p)


def read(root, name):
    return json.loads((root / name).read_text(encoding="utf-8"))


def wait_until(predicate, description, context):
    end = time.monotonic() + 8
    while time.monotonic() < end:
        context.ensure_active()
        value = predicate()
        if value:
            return value
        time.sleep(.02)
    raise ProtocolError("missing " + description)


def initialize(params):
    raw, = params["exports"]
    keys = ("slot", "module_id", "contract_version", "composition")
    identity = tuple(raw[key] for key in keys)
    check(params["protocol_version"] == PROTOCOL_VERSION and identity in {
        ("workflow", "driver", "v23", "select_one"),
        ("workflow", "leaf", "v23", "select_one"),
        ("policy", "gate", "v2", "select_one"),
    }, "unexpected export")
    return {"protocol_version": PROTOCOL_VERSION, "component_id": params["component_id"],
            "exports": [{k: raw[k] for k in keys} | {"module_features": [], "config_schema": None}]}


def policy(method, params):
    if method == "evaluate_visibility":
        allowed = params["tool_spec"]["name"] in TOOLS
    else:
        check(method == "evaluate", "unexpected policy method")
        call = params["call"]
        name = call["name"]
        no_extra_grants = params["granted_permissions"] == []
        allowed = call["args"] in TOOLS.get(name, []) and no_extra_grants
        with (Path(params["cwd"]) / "policy.jsonl").open("a",encoding="utf-8") as f:
            print(json.dumps({"op": name, "allowed": allowed, "empty_grants": no_extra_grants}), file=f)
    return {"result": "Allow" if allowed else {"Deny": {"reason": "closed fixture"}}}


def tool(context, task, name, args):
    call = {"id": str(uuid.uuid4()), "name": name, "surface": "function",
            "raw_arguments": None, "args": args}
    result = context.host_call("host.tools.execute", {"task": task, "call": call})
    check(result["call_id"] == call["id"] and result["ok"], result)
    return json.loads(result["output"])


def driver(context, task):
    root = Path(task["cwd"])
    for args in TOOLS["spawn_agent"]:
        out = tool(context, task, "spawn_agent", args)
        check(out["path"] == "/root/" + args["task_name"] and out["generation"] == 1, out)
    wait_until(lambda: all((root / f"{name}-seed.json").is_file() for name in SEEDS),
               "both real leaf entries", context)
    for operation in ("send_message", "followup_task"):
        out = tool(context, task, operation, TOOLS[operation][0])
        check(out == {"path": "/root/north", "delivery": "queued", "turn_started": False}, out)
    wait_until(lambda: (root / "north-queue.json").is_file() and (root / "south-queue.json").is_file(),
               "actual child queue counts", context)
    check(read(root, "north-queue.json") == 2 and read(root, "south-queue.json") == 0, "mailbox misroute")
    listed = tool(context, task, "list_agents", {})["agents"]
    check([(x["path"], x["generation"], x["status"]) for x in listed] ==
          [("/root/north", 1, "running"), ("/root/south", 1, "running")], listed)
    poll = lambda: tool(context, task, "wait_agent", {"timeout_ms": 0})
    check(poll()["agents"] == [], "queue acceptance is not a completion")
    mark(root, "release-north", True)
    north, = wait_until(lambda: poll()["agents"], "north settlement", context)
    check((north["path"], north["generation"], north["status"], north["summary"]) ==
          ("/root/north", 1, "completed", SUMMARY["north-2"]), north)
    listed = tool(context, task, "list_agents", {})["agents"]
    check([(x["path"], x["generation"], x["status"]) for x in listed] ==
          [("/root/north", 1, "completed"), ("/root/south", 1, "running")], listed)
    check(not (root / "release-south").exists(), "south released early")
    mark(root, "release-south", True)
    south, = wait_until(lambda: poll()["agents"], "south settlement", context)
    check((south["path"], south["generation"], south["status"], south["summary"]) ==
          ("/root/south", 1, "completed", SUMMARY["south-seed"]), south)
    check(uuid.UUID(north["child_thread_id"]) != uuid.UUID(south["child_thread_id"]), "same logical handle")
    check(poll()["agents"] == [], "second terminal delivery")
    mark(root, "proof.json", {"queue_counts_at_original_turn": {"north": 2, "south": 0},
         "completion_generations": [1, 1], "completion_order": ["north", "south"],
         "wait_empty_while_held": True, "wait_empty_after_drain": True,
         "south_running_after_north_settled": True, "distinct_logical_handles": True})
    return SUCCESS


def child_status(context):
    out = context.host_call("host.runtime.status", {})
    check(out["cancelled"] is False and type(out["queued_user_messages"]) is int, out)
    return out["queued_user_messages"]


def leaf(context, params):
    task, root = params["task"], Path(params["task"]["cwd"])
    prompt = task["text"]
    conv = params["runtime"]["conversation"]
    messages = [(m["role"], part["payload"]["Text"]["text"])
                for m in params["history"] for part in m["parts"]
                if "Text" in part["payload"]]
    rows = {"pid": os.getppid(), "session": conv["session_id"], "thread": conv["thread_id"],
            "turn": conv["turn_id"], "text_roles": [r for r, _ in messages]}
    if prompt in SEEDS.values():
        key = next(k for k, seed in SEEDS.items() if seed == prompt)
        phase = key + "-seed"
        check(messages == [("User", prompt)] and child_status(context) == 0, messages)
        mark(root, phase + ".json", rows)
        if key == "north":
            wait_until(lambda: child_status(context) == 2, "two queued north entries", context)
            mark(root, "north-queue.json", child_status(context))
        else:
            wait_until(lambda: (root / "north-queue.json").is_file(), "north queue witness", context)
            check(child_status(context) == 0, "south received north's note")
            mark(root, "south-queue.json", 0)
        wait_until(lambda: (root / ("release-" + key)).is_file(), "release " + key, context)
        if key == "south":
            check(child_status(context) == 0, "south queue changed")
    else:
        index = DIRECTED_NOTES.index(prompt)
        phase = "north-" + str(index + 1)
        users = [s for role, s in messages if role == "User"]
        assistants = [s for role, s in messages if role == "Assistant"]
        check(users == [SEEDS["north"], *DIRECTED_NOTES[:index+1]], messages)
        check(assistants == [SUMMARY["north-seed"], SUMMARY["north-1"]][:index+1], messages)
        check([r for r, _ in messages] == ["User", "Assistant"] * (index+1) + ["User"], messages)
        mark(root, phase + ".json", rows)
    return SUMMARY[phase]


def invoke(context, method, params):
    selected = context.export["module_id"]
    if selected == "gate":
        return policy(method, params)
    check(method == "run", "unexpected workflow method")
    text = leaf(context, params) if selected == "leaf" else driver(context, params["task"])
    out = {"text": text, "metadata": None}
    context.host_call("host.events.emit", {"event": {"TurnFinished": {"output": out}}})
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None, "parts": [
        {"part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
         "payload": {"Text": {"text": text}}}], "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": out, "new_messages": [message],
                                            "history_replacement": None, "compactions": []}}


run_component(initialize, invoke)
