"""Synthetic v3 component. Only local fixture recordings, no external services."""
import os
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from component_runtime import run_component

log = Path(sys.argv[2])
label = sys.argv[3]
settings = {}


def note(event):
    with log.open("a") as handle:
        handle.write(f"{os.getpid()} {event}\n")


def initialize(inputs):
    assert inputs["protocol_version"] == "v3"
    expected = {
        ("model", "same"): "v14", ("context", "same"): "v3",
        ("policy", "same"): "v2", ("session_storage", "same"): "v2",
        ("workflow", "same"): "v23", ("context_provider", "same"): "v4",
        ("hook", "z"): "v8", ("hook", "a"): "v8",
    }
    result = []
    for item in inputs["exports"]:
        key = item["slot"], item["module_id"]
        assert item["contract_version"] == expected.pop(key)
        assert item["composition"] == ("ordered_many" if key[0] in ("hook", "context_provider") else "select_one")
        settings[key] = item["module_config"]
        output = {k: item[k] for k in ("slot", "module_id", "contract_version", "composition")}
        result.append(dict(output, module_features=[], config_schema=None))
    assert not expected
    assert settings["model", "same"]["generation"] == label
    note("init")
    return dict(protocol_version="v3", component_id=inputs["component_id"], exports=result)


def invoke(ctx, method, params):
    slot, module = ctx.export["slot"], ctx.export["module_id"]
    config = settings[slot, module]
    tag = f"{slot}/{module}/{method}"
    if slot == "hook":
        tag += "/" + params["event"]["event"]
    note(tag)
    if slot == "hook" and method == "hook.invoke":
        return {"result": {"action": "continue"}}
    if slot == "model" and method == "describe":
        assert params["model"] == {"provider": "same", "model": "fixture"}
        return config["descriptor"]
    if slot == "model" and method == "stream":
        assert params["request"]["model"]["provider"] == "same"
        assert params["stream"] is False
        return {"event_count": 0, "terminal": config["terminal"]}
    if slot == "context" and method == "build":
        chunks = ctx.host_call("host.context.provide", {
            "provider_id": "same", "task": params["task"], "metadata": {"marker": label},
        })
        assert chunks == []
        return {"result": {"chunks": chunks, "summary": label, "token_estimate": 1}}
    if slot == "context_provider" and method == "provide":
        assert params["input"]["metadata"]["marker"] == label, params
        return {"result": []}
    if slot == "workflow" and method == "run":
        runtime = params["runtime"]
        assert runtime["workflow_timeout_ms"] == (7100 if label == "one" else 0)
        assert runtime["model_timeout_ms"] == 8100
        assert runtime["conversation"] is None
        bundle = ctx.host_call("host.context.build", {"task": params["task"]})
        assert bundle["summary"] == label
        return {"status": "success", "result": {
            "output": {"text": "done-" + label, "metadata": {}}, "new_messages": [],
            "history_replacement": None, "compactions": [],
        }}
    if slot == "policy" and method == "evaluate_visibility":
        return {"result": {"Deny": {"reason": label}}}
    if slot == "session_storage" and method == "execute":
        return {"result": "sessions", "sessions": []}
    raise AssertionError(tag)


run_component(initialize, invoke)
