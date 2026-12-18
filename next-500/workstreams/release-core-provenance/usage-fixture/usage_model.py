#!/usr/bin/env python3
"""Test-only local process model. Never network/auth, only fixed test read_file calls."""
import uuid
from component_runtime import (
    ProtocolError, advertised_export, component_manifest, require_initialize_export,
    require_initialize, require_object, run_component,
)

MODELS = {"fixture-usage"}
MARKER_PREFIX = "PROTEUS_RELEASE_USAGE_"
CASES = {
    "weighted": ((100, 90), (100, 50)),
    "unequal": ((100, 90), (50, 25)),
    "missing": ((100, 90), (100, None)),
    "zero": ((100, 0), (100, 0)),
}

def check(condition, why):
    if not condition:
        raise ProtocolError(why)

def initialize(params):
    params = require_initialize(params)
    check(isinstance(params["exports"], list) and len(params["exports"]) == 1,
          "expected exactly one isolated model export")
    export = require_initialize_export(params["exports"][0])
    check(tuple(export[field] for field in ("slot", "module_id", "contract_version", "composition"))
          == ("model", "fake", "v1", "select_one"), "wrong fixture export")
    admitted = advertised_export(export)
    admitted["module_features"] = [
        name for name in export["host_features"]
        if name in {"model.catalog.v1", "model.quota.v1"}
    ]
    return component_manifest(params["component_id"], [admitted])

def parts(message):
    return [part["payload"] for part in message["parts"]]

def response(payload, calls, usage):
    return {"event_count": 0, "terminal": {"kind": "response", "response": {
        "messages": [{
            "id": str(uuid.uuid4()), "role": "Assistant", "phase": None,
            "parts": [{
                "part_id": str(uuid.uuid4()), "provenance": "model",
                "scope": "conversation", "payload": payload,
            }],
            "name": None, "tool_call_id": None, "metadata": None,
        }],
        "tool_calls": calls,
        "finish_reason": "ToolCalls" if calls else "Stop",
        "usage": {
            "input_tokens": usage[0], "cached_input_tokens": usage[1], "output_tokens": 17,
            "cache_creation_input_tokens": None, "reasoning_output_tokens": None,
        },
        "end_turn": None,
        "provider_metadata": {"provider": "release-usage-fixture"},
    }}}

def invoke(context, method, raw):
    check(context.export == {"slot": "model", "module_id": "fake"}, "wrong model scope")
    if method == "describe":
        params = require_object(raw, {"model"}, "describe")
        check(params["model"]["provider"] == "fake" and params["model"]["model"] in MODELS,
              "wrong fixture model")
        return {"adapter_id": "release-usage-fixture",
                "capabilities": {
                    "supports_compaction": False, "supports_tools": True,
                    "supports_parallel_tool_calls": False, "supports_freeform_tools": False,
                    "supports_streaming": False, "supports_json_schema": False,
                    "supports_system_role": True, "supports_developer_role": True,
                    "supports_cache_hints": False, "supports_reasoning_config": False,
                    "supports_image_input": False, "supports_file_input": False,
                    "provider_hosted_tools": [], "max_input_tokens": 16_000, "max_output_tokens": 2_048,
                },
                "hosted_tools": [], "session_options": []}
    if method in {"catalog", "quota"}:
        check(raw is None, "metadata input must be null")
        return None
    check(method == "stream", "unexpected model operation")
    params = require_object(raw, {"request", "stream"}, "stream")
    request = params["request"]
    check(request["model"] == {"provider": "fake", "model": "fixture-usage"},
          "wrong fixture model request")
    check(request["operation"] == "Complete", "fixture only supports completion")
    messages = request["messages"]
    index = next((i for i in range(len(messages) - 1, -1, -1)
                  if messages[i]["role"] == "User"), None)
    check(index is not None, "missing fixture prompt")
    user = [part["Text"]["text"] for part in parts(messages[index]) if "Text" in part]
    check(len(user) == 1, "fixture expects one prompt")
    case = next((name for name in CASES if user[0] == f"read_file usage-{name}.txt"), None)
    check(case is not None, "fixture only accepts fixed usage-*.txt paths")
    seen_calls = [part["ToolCall"]["call"] for message in messages[index + 1:]
                  for part in parts(message) if "ToolCall" in part]
    seen_results = [part["ToolResult"]["result"] for message in messages[index + 1:]
                    for part in parts(message) if "ToolResult" in part]
    if not seen_calls and not seen_results:
        check(any(tool["name"] == "read_file" for tool in request["tools"]),
              "stock workflow did not expose read_file")
        call = {"id": str(uuid.uuid4()), "name": "read_file", "args": {"path": f"usage-{case}.txt"},
                "surface": "function", "raw_arguments": None}
        return response({"ToolCall": {"call": call}}, [call], CASES[case][0])
    check(len(seen_calls) == len(seen_results) == 1, "expected one completed stock tool call")
    check(seen_calls[0]["name"] == "read_file" and seen_calls[0]["args"] == {"path": f"usage-{case}.txt"},
          "tool identity changed")
    result = seen_results[0]
    check(result["call_id"] == seen_calls[0]["id"], "unexpected tool result")
    check(MARKER_PREFIX + case.upper() in str(result), "read_file did not return fixture file data")
    return response({"Text": {"text": "Fixture final: " + MARKER_PREFIX + case.upper()}},
                    [], CASES[case][1])

if __name__ == "__main__":
    run_component(initialize, invoke)
