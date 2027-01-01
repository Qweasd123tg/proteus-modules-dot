#!/usr/bin/env python3
"""Synthetic before_model control only: replace one immutable part with a new part ID."""
import copy
from pathlib import Path
import sys
from uuid import NAMESPACE_URL, uuid5

sys.dont_write_bytecode = True
# CLI constructs this path only from clean, pinned Core source.
sys.path.insert(0, str(Path(sys.argv[1]).resolve(strict=True)))
from component_runtime import ProtocolError, advertised_export, component_manifest, run_component

OLD = "SYNTHETIC_OLD_TAIL_v1"
NEW = "SYNTHETIC_OLD_TAIL_v2"


def initialize(params):
    bindings = params["exports"]
    if len(bindings) != 1:
        raise ProtocolError("expected one lab hook")
    spec = bindings[0]
    if (spec["slot"], spec["module_id"], spec["contract_version"]) != (
        "hook", "lab.warm_prefix", "v1"
    ):
        raise ProtocolError("unexpected lab hook binding")
    exported = advertised_export(spec)
    if "hook.no_conversation.v1" in spec["host_features"]:
        exported["module_features"] = ["hook.no_conversation.v1"]
    return component_manifest(params["component_id"], [exported])


def invoke(context, method, params):
    context.ensure_active()
    if method != "hook.invoke":
        raise ProtocolError("unexpected lab hook method")
    event = params["event"]
    if event["event"] != "before_model" or event["origin"] != "direct":
        return {"result": {"action": "continue"}}
    request = event["request"]
    rows = request["messages"]
    edited_at = None
    have_live_result = False
    for i, row in enumerate(rows):
        for part in row["parts"]:
            payload = part["payload"]
            if payload.get("Text", {}).get("text") == OLD:
                if edited_at is not None or row["role"] != "Assistant" or len(row["parts"]) != 1:
                    raise ProtocolError("ordinary canonical tail is ambiguous")
                edited_at = i
            result = payload.get("ToolResult", {}).get("result", {})
            if result.get("ok") and "SYNTHETIC_WARM_PREFIX_LIVE_" in result["output"]:
                have_live_result = True
    if not have_live_result:
        return {"result": {"action": "continue"}}
    if edited_at is None or edited_at < len(rows) - 16:
        raise ProtocolError("fixture failed to keep the small rewrite near the tail")
    row = copy.deepcopy(rows[edited_at])
    part = row["parts"][0]
    part["part_id"] = str(uuid5(NAMESPACE_URL, f"proteus-model-prefix-lab/{part['part_id']}"))
    part["payload"]["Text"]["text"] = NEW
    rows[edited_at] = row
    context.ensure_active()
    return {"result": {"action": "model_context", "messages": rows,
                       "instructions": request["instructions"]}}


if __name__ == "__main__":
    run_component(initialize, invoke)
