"""Verify 08f DTO expansion with pinned wire shapes and a mock callback transport."""
import ast
import hashlib
import json
from pathlib import Path
import resource
import tempfile
import threading
import time
import uuid

D = Path(__file__).resolve().parent
FIXTURE = D / "next/crates/proteus-core/tests/fixtures/process_model.py"
LIMIT = 4 * 1024 * 1024
TEXT_BYTES = 320 * 1024
MESSAGES = 16


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def corpus(expanded):
    messages, events = [], []
    for i in range(MESSAGES):
        msg_id = str(uuid.UUID(int=1000 + i))
        text = f"{i:04}:" + ("x" * (TEXT_BYTES - 5) if expanded else "")
        message = {
            "id": msg_id, "role": "Assistant", "phase": None,
            "name": None, "tool_call_id": None, "metadata": None,
            "parts": [{"part_id": str(uuid.UUID(int=2000 + i)), "provenance": "model",
                       "scope": "conversation", "payload": {"Text": {"text": text}}}],
        }
        messages.append(message)
        events.extend([
            {"TextDelta": {"message_id": msg_id, "phase": None, "text": "x"}},
            {"MessageCompleted": {"message": message}},
        ])
    return {
        "events": events,
        "terminal": {"kind": "response", "response": {
            "messages": messages, "finish_reason": "Stop", "tool_calls": [],
            "usage": None, "end_turn": None, "provider_metadata": None,
        }},
    }


class Context:
    export = {"module_id": "test"}

    def __init__(self):
        self.calls = []

    def on_cancel(self, _):
        pass

    def host_call(self, method, params):
        assert method == "host.model.emit"
        self.calls.append(params)


def main():
    # Compile just fixture functions as Python bytecode in memory, not Rust / no import side effects.
    tree = ast.parse(FIXTURE.read_text())
    keep = [node for node in tree.body if isinstance(node, ast.FunctionDef)
            and node.name in {"fill_pressure_text", "invoke"}]
    assert len(keep) == 2
    settings = {}
    ns = {"settings": settings, "Path": Path, "json": json, "threading": threading, "time": time}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(FIXTURE), "exec"), ns)

    original = corpus(True)
    original_bytes = encoded(original)
    terminal_bytes = len(encoded(original["terminal"]["response"]))
    template = encoded(corpus(False) | {"text_bytes": TEXT_BYTES})
    assert len(template) <= 16 * 1024 < LIMIT < len(original_bytes)
    assert LIMIT < terminal_bytes < 7 * 1024 * 1024

    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMIT, LIMIT))
    results = []
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        root = Path(tmp)
        dataset, release, marker = (root / key for key in ("dataset", "release", "marker"))
        dataset.write_bytes(template)
        release.write_text("go")
        for bad_count in (False, True):
            settings["test"] = {"mode": "approval_pressure", "pressure_release": release,
                                "pressure_dataset": dataset, "pressure_bad_count": bad_count,
                                "marker": marker}
            cx = Context()
            result = ns["invoke"](cx, "stream", {"request": {"model": {"model": "fixture"}}, "stream": {}})
            projected = {"events": [c["event"] for c in cx.calls], "terminal": result["terminal"]}
            assert encoded(projected) == original_bytes
            assert [call["sequence"] for call in cx.calls] == list(range(2 * MESSAGES))
            assert result["event_count"] == 2 * MESSAGES + int(bad_count)
            assert marker.read_text() == str(2 * MESSAGES)
            results.append({"bad_count": bad_count, "callbacks": len(cx.calls),
                            "claimed_event_count": result["event_count"],
                            "marker": marker.read_text()})
    print(json.dumps({"fixture_ast": True, "file_limit_bytes": LIMIT, "compact_fixture_bytes": len(template),
                      "old_mock_fixture_bytes": len(original_bytes), "terminal_response_bytes": terminal_bytes,
                      "total_message_text_bytes": MESSAGES * TEXT_BYTES, "payload_encoding_equal": True,
                      "fixture_projection_sha256": hashlib.sha256(original_bytes).hexdigest(),
                      "cases": results, "rust_built": False, "native_process_run": False,
                      "callback_transport": "mock"}, indent=2))


if __name__ == "__main__":
    main()
