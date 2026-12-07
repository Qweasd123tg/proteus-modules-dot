"""P7 fixture: a dead retained child never silently becomes a fresh child."""
import json
import os
import uuid
from pathlib import Path

from component_runtime import PROTOCOL_VERSION, ProtocolError, run_component

CONFIG = None
IDENTITY = None
A = "A private fact indigo 119"
B = "Explicit fresh summary amber 42"
STALE = "Old task follow-up"
DENIED = "Disallowed replacement"
SUMMARY = "P7 dead refused; fresh isolated"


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
        ("workflow", "choice", "v23", "select_one"): None,
        ("workflow", "leaf", "v23", "select_one"): ("label", ("alpha",)),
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


def ensure(ok, msg):
    if not ok: raise ProtocolError(msg)


def gate(method, p):
    if method == "evaluate_visibility": return {"result":"Allow"}
    ensure(method == "evaluate", "unexpected policy method")
    args = p["call"]["args"]
    prompt = args.get("prompt")
    shape = set(args) == ({"agent_type","description","prompt","task_id"} if prompt == STALE else {"agent_type","description","prompt"})
    allowed = (p["call"]["name"] == "task" and shape and args.get("agent_type") == "alpha"
               and args.get("description") == "synthetic child" and prompt in (A, STALE, B))
    record(p["cwd"], "gate.jsonl", {"label": {A:"A",B:"B",DENIED:"denied",STALE:"stale"}[prompt],
           "allow":allowed,"grants":p["granted_permissions"],"had_task_id":"task_id" in args})
    return {"result": "Allow" if allowed else {"Deny":{"reason":"fresh denied by current policy"}}}


def execute(c, t, prompt, old=None):
    args = {"agent_type":"alpha","description":"synthetic child","prompt":prompt}
    if old is not None: args["task_id"] = old
    call = {"id":str(uuid.uuid4()),"name":"task","surface":"function","raw_arguments":None,"args":args}
    result, = c.host_call("host.tools.execute_batch", {"task":t,"calls":[call]})
    ensure(result["call_id"] == call["id"], "correlation")
    return result


def positive(result, label):
    m = result["metadata"]
    ensure(result["ok"] and m["resumable"] and m["status"] == "completed", "not resumable")
    thread = str(uuid.UUID(m["child_thread_id"]))
    session = str(uuid.UUID(m["subagent_session"]["session_id"]))
    ensure(result["output"] == f"{label} done\n\n[task_id: {thread}]", "printed handle")
    return session, thread


def invoke(c, method, p):
    if IDENTITY == "choice_gate": return gate(method,p)
    ensure(method == "run", "unexpected workflow method")
    t = p["task"]; wd = Path(t["cwd"]); prompt = t["text"]
    if IDENTITY == "leaf":
        label = {A:"A",B:"B"}[prompt]
        ensure(len(p["history"]) == 1, f"{label}: prior messages present")
        msg, = p["history"]
        part, = msg["parts"]
        ensure(msg["role"] == "User" and part["payload"] == {"Text":{"text":prompt}}, "not isolated")
        ident = p["runtime"]["conversation"]
        record(wd, "leaves.jsonl", {"label":label,"pid":os.getppid(),"sid":ident["session_id"],
               "thread":ident["thread_id"],"history_rows":len(p["history"]),"prompt_only":True})
        text = label + " done"
    elif IDENTITY == "choice" and prompt == "run dead witness":
        import time
        sa, ta = positive(execute(c,t,A),"A")
        (wd/"ready").touch()
        for _ in range(800):
            if (wd/"exited").is_file(): break
            time.sleep(.02)
        else: raise ProtocolError("observer did not confirm process exit")
        old = execute(c,t,STALE,ta)
        ensure(not old["ok"] and "unknown task_id (subagent child process exited)" in str(old["error"]),
               f"unexpected stale outcome: {old!r}")
        def launches(): return len((Path(__file__).resolve().parent/"attempts.jsonl").read_text().splitlines())
        ensure(launches() == 1, "stale request started another process")
        denied = execute(c,t,DENIED)
        ensure(not denied["ok"] and denied["error"] == "fresh denied by current policy", "admission bypass")
        ensure(launches() == 1, "denied request started another process")
        sb, tb = positive(execute(c,t,B),"B")
        ensure(sa != sb and ta != tb, "new task recycled identity")
        record(wd, "summary.jsonl", {"a":[sa,ta],"b":[sb,tb],"stale_error":old["error"],
               "launches_after_stale":1,"launches_after_denied":1,"fresh_requested_without_id":True})
        text = SUMMARY
    else: raise ProtocolError("unexpected fixture prompt")
    output = {"text":text,"metadata":None}
    c.host_call("host.events.emit", {"event":{"TurnFinished":{"output":output}}})
    msg = {"id":str(uuid.uuid4()),"role":"Assistant","phase":None,"name":None,"tool_call_id":None,
           "metadata":None,"parts":[{"part_id":str(uuid.uuid4()),"provenance":"model",
           "scope":"conversation","payload":{"Text":{"text":text}}}]}
    return {"status":"success","result":{"output":output,"new_messages":[msg],"history_replacement":None,"compactions":[]}}


if __name__ == "__main__": run_component(initialize,invoke)
