"""Compare description and rejection with inert hosted-tool config. No inference."""
import hashlib
import json
import queue
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

CAPABILITIES = {"hosted_tools": ["web_search", "file_search"]}


def frame(i, method, params):
    return (json.dumps({"jsonrpc": "2.0", "id": f"h:1:{i}", "method": method,
                        "params": params}) + "\n").encode()


def run(executable, cwd, config, expected):
    binding = {"slot": "model", "module_id": "hosted-fixture"}
    init = frame(0, "initialize", {"protocol_version": "v3", "component_id": "fixture",
        "exports": [binding | {"contract_version": "v14", "composition": "select_one",
            "module_config": config, "host_features": []}]})
    if expected is None:
        proc = subprocess.run([executable], input=init, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, cwd=cwd, timeout=10)
    else:
        request = frame(1, "describe", {"export": binding,
            "lineage": {"root_invocation_id": "h:1:1", "parent_invocation_id": None, "depth": 0},
            "params": {"model": {"provider": "hosted-fixture", "model": "synthetic"}}})
        with subprocess.Popen([executable], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, cwd=cwd) as child:
            lines = queue.Queue()
            def read():
                for line in child.stdout:
                    lines.put(line)
                lines.put(b"")
            threading.Thread(target=read, daemon=True).start()
            try:
                stdout = b""
                for msg in (init, request):
                    child.stdin.write(msg)
                    child.stdin.flush()
                    line = lines.get(timeout=8)
                    assert line, (child.poll(), child.stderr.read())
                    stdout += line
                child.stdin.close()
                status = child.wait(timeout=8)
                proc = subprocess.CompletedProcess([executable], status, stdout, child.stderr.read())
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=5)
    if expected is not None:
        assert proc.returncode == 0, proc
        ack, description = [json.loads(line) for line in proc.stdout.splitlines()]
        assert ack["id"] == "h:1:0" and len(ack["result"]["exports"]) == 1, ack
        assert description["id"] == "h:1:1", description
        assert [x["name"] for x in description["result"]["hosted_tools"]] == expected, description
    else:
        assert proc.returncode != 0 and b"hosted_tools" in proc.stderr, proc
    return proc.returncode, proc.stdout, proc.stderr


def main(before, after):
    before, after = Path(before).resolve(), Path(after).resolve()
    cases = [
        ({}, []),
        ({"hosted_tools": {}}, []),
        ({"hosted_tools": {"web_search": {"allowed_domains": ["example.test"]}}}, ["web_search"]),
        ({"hosted_tools": {"file_search": {"vector_store_ids": ["vs_fixture"]}}}, ["file_search"]),
        ({"hosted_tools": {"web_search": {}, "file_search": {"vector_store_ids": ["vs_fixture"]},
                           "max_tool_calls": 3}}, ["web_search", "file_search"]),
        ({"hosted_tools": {"unrecognized": {"fixture": "雪" * 32768}}}, None),
        ({"hosted_tools": {"file_search": {"vector_store_ids": ["vs_fixture", "vs_fixture"]}}}, None),
        ({"hosted_tools": {"web_search": {"allowed_domains": [7]}}}, None),
        ({"hosted_tools": {"max_tool_calls": 0}}, None),
        ({"hosted_tools": {"web_search": {}}, "capabilities": {}}, None),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        digest = hashlib.sha256()
        count = 0
        for idx, (options, expected) in enumerate(cases):
            cfg = {"implementation": "openai", "base_url": "http://127.0.0.1:9",
                   "capabilities": CAPABILITIES} | options
            old, new = [run(bin, tmp, cfg, expected) for bin in [before, after]]
            assert old == new, (idx, old, new)
            count += len(old[1].splitlines())
            digest.update(old[1]); digest.update(old[2])
        print(len(cases), count, digest.hexdigest())


if __name__ == "__main__":
    main(*sys.argv[1:])
