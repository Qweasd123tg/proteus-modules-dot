"""Synthetic model for one configured, read-only rectangle tool."""
import json
import sys
import uuid

sys.path.insert(0, sys.argv[1])
from component_runtime import ProtocolError, run_component

MODULE = "geometry-model"
TOOL = "rectangle_area"
DISABLED = "geometry disabled witness"
ENABLED = "geometry enabled witness"
RESULT = {"area_mm2": 187}
ARGS = {"width_mm": 11, "height_mm": 17}


def initialize(params):
    export, = params["exports"]
    if (export["slot"], export["module_id"], export["contract_version"], export["composition"]) != (
        "model", MODULE, "v14", "select_one"
    ):
        raise ProtocolError("unexpected geometry model binding")
    return {"protocol_version": "v3", "component_id": params["component_id"], "exports": [
        {**{key: export[key] for key in ("slot", "module_id", "contract_version", "composition")},
         "module_features": [], "config_schema": None}
    ]}


def invoke(_context, method, params):
    if method == "describe":
        return {"adapter_id": MODULE, "hosted_tools": [], "capabilities": {
            "supports_tools": True, "supports_parallel_tool_calls": False,
            "supports_freeform_tools": False, "supports_streaming": False,
            "supports_json_schema": False, "supports_system_role": True,
            "supports_developer_role": True, "supports_cache_hints": False,
            "supports_reasoning_config": False, "supports_image_input": False,
            "supports_file_input": False, "provider_hosted_tools": [],
            "max_input_tokens": 16_000, "max_output_tokens": 2_048,
        }}
    if method in ("catalog", "quota"):
        return None
    if method != "stream":
        raise ProtocolError("expected stream")
    request = params["request"]
    messages = request["messages"]
    pos = max(i for i, msg in enumerate(messages) if msg["role"] == "User")
    user_text = "".join(part["payload"].get("Text", {}).get("text", "") for part in messages[pos]["parts"])
    results = [part["payload"]["ToolResult"]["result"] for message in messages[pos + 1:]
               for part in message["parts"] if "ToolResult" in part["payload"]]
    exposed = sum(tool["name"] == TOOL for tool in request["tools"])
    call = None
    if user_text == "seed unrelated ordinary turn" and not exposed and not results:
        payload = {"Text": {"text": "synthetic seed finished"}}
    elif user_text == DISABLED:
        if exposed or results:
            raise ProtocolError("disabled geometry tool was exposed or executed")
        payload = {"Text": {"text": "disabled lookup not exposed"}}
    elif user_text == ENABLED and not results:
        if exposed != 1:
            raise ProtocolError("explicitly enabled geometry tool not exposed exactly once")
        call = {"id": str(uuid.uuid4()), "name": TOOL, "args": ARGS,
                "surface": "function", "raw_arguments": None}
        payload = {"ToolCall": {"call": call}}
    elif user_text == ENABLED and len(results) == 1:
        result, = results
        if not result["ok"] or json.loads(result["output"]) != RESULT:
            raise ProtocolError("unexpected native rectangle result")
        payload = {"Text": {"text": "native geometry result: " + result["output"]}}
    else:
        raise ProtocolError("unexpected synthetic prompt/results")
    message = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None, "name": None,
               "tool_call_id": None, "metadata": None, "parts": [{"part_id": str(uuid.uuid4()),
               "provenance": "model", "scope": "conversation", "payload": payload}]}
    return {"event_count": 0, "terminal": {"kind": "response", "response": {
        "messages": [message], "tool_calls": [call] if call else [],
        "finish_reason": "ToolCalls" if call else "Stop", "usage": None,
        "end_turn": None, "provider_metadata": None,
    }}}


if __name__ == "__main__":
    run_component(initialize, invoke)
