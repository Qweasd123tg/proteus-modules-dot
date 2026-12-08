"""Synthetic Workflow/v23; obtains and commits public SDK preparation without a model callback."""
from pathlib import Path
import uuid
from component_runtime import PROTOCOL_VERSION, run_component

ROOT = Path(__file__).resolve().parent
REASON = "fixture_summary"

def initialize(params):
    r, = params["exports"]
    assert (r["slot"], r["module_id"], r["contract_version"], r["composition"]) == (
        "workflow", "witness", "v23", "select_one")
    return {"protocol_version": PROTOCOL_VERSION, "component_id": params["component_id"],
            "exports": [{k: r[k] for k in ("slot", "module_id", "contract_version", "composition")}
                        | {"module_features": [], "config_schema": None}]}

def text_of(message):
    part, = message["parts"]
    return part["payload"]["Text"]["text"]

def invoke(peer, method, p):
    assert method == "run"
    mode = (ROOT / "mode").read_text()
    prompt = p["task"]["text"]
    progress = {"history_replacement": None, "new_messages": [], "compactions": []}
    if prompt.startswith("compact request"):
        source = p["history"]
        assert [text_of(m) for m in source[::2]] == ["oldest seed", "retained seed", prompt]
        accepted = peer.host_call("host.context.prepare", {"input": {
            "messages": source, "request": None, "token_estimate": None, "window_tokens": None, "reason": REASON}})
        out = accepted["output"]
        if mode == "off":
            assert not out["changed"] and out["messages"] == source
        else:
            assert out["changed"] and accepted["target"] is not None
            report = {
                "changed": True, "user_message_replacements": out["user_message_replacements"], "reason": REASON,
                "input_messages": len(source), "output_messages": len(out["messages"]),
                "original_token_estimate": out["original_token_estimate"], "output_token_estimate": out["token_estimate"],
                "trigger_tokens": out["trigger_tokens"], "summary_source": out["summary_source"],
                "skipped_reason": out["skipped_reason"], "summary": out["summary"], "metadata": out["metadata"],
            }
            progress = {"new_messages": [], "history_replacement": out["messages"], "compactions": [report]}
            target = accepted["target"]
            if mode == "stale_target":
                target = target | {"revision": target["revision"] + 1}
            ack = peer.host_call("host.history.checkpoint", {"history": progress, "tool_results": [],
                                                             "preparation_target": target})
            assert ack["revision"] == target["revision"] + 1 and ack["messages"] == out["messages"], ack
            assert ack["history"] == progress
            progress = ack["history"]
    elif prompt == "fresh continuation":
        messages = [text_of(m) for m in p["history"]]
        expected = ["retained seed", "reply: retained seed", "summary(first,second)",
                    "reply: compact request first; compact request second", "fresh continuation"]
        if mode != "valid":
            expected = ["oldest seed", "reply: oldest seed", "retained seed", "reply: retained seed",
                        "compact request first; compact request second"]
            if mode == "off":
                expected.append("reply: compact request first; compact request second")
            expected.append("fresh continuation")
        assert messages == expected, messages
        # A real request in both arms: live-hook control must receive this event;
        # the disabled subscription must not, despite retaining the same export.
        observed = peer.host_call("host.context.prepare", {"input": {
            "messages": p["history"], "request": None, "token_estimate": None,
            "window_tokens": None, "reason": "cold_context_probe"}})
        assert observed["output"]["messages"] == p["history"]
        assert not observed["output"]["changed"]

    output = {"text": "reply: " + prompt, "metadata": None}
    peer.host_call("host.events.emit", {"event": {"TurnFinished": {"output": output}}})
    msg = {"id": str(uuid.uuid4()), "role": "Assistant", "phase": None, "parts": [{
        "part_id": str(uuid.uuid4()), "provenance": "model", "scope": "conversation",
        "payload": {"Text": {"text": output["text"]}}}], "name": None, "tool_call_id": None, "metadata": None}
    return {"status": "success", "result": {"output": output,
            "new_messages": [*progress["new_messages"], msg],
            "history_replacement": progress["history_replacement"], "compactions": progress["compactions"]}}

run_component(initialize, invoke)
