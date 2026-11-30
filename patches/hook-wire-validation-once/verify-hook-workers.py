"""Compare raw replies from the real Codex Context Preparation worker."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

FEATURE = "hook.context_preparation_diagnostics.v1"
MODULE = "codex_compact"


def identity(n):
    return f"00000000-0000-0000-0000-{n:012x}"


def requests(root, offered):
    export = {"slot": "hook", "module_id": MODULE}
    binding = {**export, "contract_version": "v8", "composition": "ordered_many",
               "module_config": {}, "host_features": [FEATURE] if offered else []}
    yield {"jsonrpc": "2.0", "id": "h:7:0", "method": "initialize",
           "params": {"protocol_version": "v3", "component_id": "hook-fixture", "exports": [binding]}}
    messages = [{
        "id": identity(1), "role": "User", "phase": None, "name": None, "tool_call_id": None,
        "metadata": None, "parts": [{"part_id": identity(2), "scope": "conversation",
          "provenance": "user", "payload": {"Text": {"text": "Ж🦀" * 32768}}}]
    }]
    events = [
        {"event": "before_context", "input": {"messages": messages, "request": None,
           "token_estimate": 11, "window_tokens": None, "reason": None},
         "output": {"messages": messages, "user_message_replacements": [], "changed": False,
           "summary": None, "token_estimate": None, "original_token_estimate": None,
           "trigger_tokens": None, "summary_source": None, "skipped_reason": None,
           "metadata": None}, "model_capabilities": None, "target": None},
        {"event": "turn_settled", "status": "success", "output": None, "error": None},
    ]
    for index, event in enumerate(events, 1):
        id_ = f"h:7:{index}"
        yield {"jsonrpc": "2.0", "id": id_, "method": "hook.invoke",
               "params": {"export": export,
                 "lineage": {"root_invocation_id": id_, "parent_invocation_id": None, "depth": 0},
                 "params": {"event": event, "attribution": {"execution_id": identity(3), "agent": None},
                   "cwd": str(root), "conversation": None}}}


def run(executable, root, offered):
    frames = []
    with subprocess.Popen([executable], cwd=root, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        try:
            for request in requests(root, offered):
                proc.stdin.write((json.dumps(request, ensure_ascii=False) + "\n").encode())
                proc.stdin.flush()
                frame = proc.stdout.readline()
                result = json.loads(frame)
                assert result["id"] == request["id"] and "error" not in result, result
                frames.append(frame)
            proc.stdin.close()
            assert proc.wait(timeout=10) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
    initialized, response, unchanged = map(json.loads, frames)
    assert initialized["result"]["exports"][0]["module_features"] == ([FEATURE] if offered else [])
    report = response["result"]["result"]
    if offered:
        assert report["action"] == "context_preparation_diagnostics"
        assert report["diagnostics"]["skipped_reason"] == "no_trigger_threshold"
    else:
        assert report["action"] == "context_preparation"
        assert report["output"]["messages"][0]["parts"][0]["payload"]["Text"]["text"] == "Ж🦀" * 32768
        assert not report["output"]["changed"]
    assert unchanged["result"]["result"] == {"action": "continue"}
    return frames


def main():
    baseline, candidate = (Path(arg).resolve() for arg in sys.argv[1:])
    with tempfile.TemporaryDirectory() as temp:
        for offered in (False, True):
            before = run(baseline, Path(temp), offered)
            after = run(candidate, Path(temp), offered)
            assert before == after
            payload = b"".join(after)
            print("negotiated", offered, "frames", len(after), "bytes", len(payload), sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
