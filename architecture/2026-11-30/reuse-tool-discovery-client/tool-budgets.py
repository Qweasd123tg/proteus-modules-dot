"""Inert local component for the tool discovery/invocation budget witness."""
import sys
import time

sys.path.insert(0, sys.argv[1])
from component_runtime import ProtocolError, run_component  # noqa: E402

NAMES = ("fixture_fast", "fixture_delayed")
BUDGETS = (10, 20)


def initialize(params):
    exports = []
    for item in params["exports"]:
        assert (item["slot"], item["contract_version"], item["composition"]) == ("tool", "v7", "ordered_many")
        exports.append({key: item[key] for key in ("slot", "module_id", "contract_version", "composition")}
                       | {"module_features": [], "config_schema": None})
    return {"protocol_version": "v3", "component_id": params["component_id"], "exports": exports}


def invoke(context, method, params):
    if method == "list":
        return {"result": [{"spec": {
            "name": name, "description": "Synthetic budget fixture",
            "input_schema": {"type": "object"},
            "surface": {"kind": "function", "strict": False, "output_schema": None},
            "safety": "ReadOnly", "supports_parallel_tool_calls": False,
            "timeout_ms": budget, "metadata": {},
        }, "model_visible": True, "user_command": None} for name, budget in zip(NAMES, BUDGETS)]}
    call = params["call"]
    if method != "invoke" or call["name"] not in NAMES:
        raise ProtocolError("wrong fixture call")
    if call["name"] == "fixture_delayed":
        time.sleep(0.65)
    return {"result": {"call_id": call["id"], "ok": True, "output": call["name"],
                       "content": [], "error": None, "metadata": {}}}


run_component(initialize, invoke)
