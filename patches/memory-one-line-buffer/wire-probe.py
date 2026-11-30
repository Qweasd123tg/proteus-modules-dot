"""Compare two shipping worker binaries with disposable, synthetic JSONL files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def call(binary, path, operations):
    init = {"protocol_version": "v3", "component_id": "memory-fixture", "exports": [
        {"slot": "tool", "module_id": "jsonl_memory", "contract_version": "v7",
         "composition": "ordered_many", "module_config": {"path": str(path)},
         "host_features": []},
    ]}
    words = [dict(jsonrpc="2.0", id="h:1:0", method="initialize", params=init)]
    for index, (name, args) in enumerate(operations, 1):
        ident = f"h:1:{index}"
        words.append(dict(jsonrpc="2.0", id=ident, method="invoke", params={
            "export": {"slot": "tool", "module_id": "jsonl_memory"},
            "lineage": {"root_invocation_id": ident, "parent_invocation_id": None, "depth": 0},
            "params": {
                "call": {"id": "probe-" + str(index), "name": name, "args": args,
                         "surface": "function", "raw_arguments": None},
                "cwd": str(path.parent),
                "attribution": {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None},
                "skills": {"disabled": [], "packages": []},
            },
        }))
    with subprocess.Popen([str(binary)], text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as worker:
        replies = []
        for frame in words:
            worker.stdin.write(json.dumps(frame, ensure_ascii=False) + "\n")
            worker.stdin.flush()
            line = worker.stdout.readline()
            assert line, worker.stderr.read()
            reply = json.loads(line)
            assert reply["id"] == frame["id"], reply
            replies.append(reply)
        worker.stdin.close()
        assert worker.wait(timeout=6) == 0, worker.stderr.read()
        return replies


def run(binary, root):
    path = root / "memory.jsonl"
    content = "synthetic sample: café ☕\n" * 1024
    write = call(binary, path, [
        ("remember_fact", {"kind": "fact", "content": content,
                           "metadata": {"nested": {"factor": 1.2345678901234567, "flag": True}}}),
        ("remember_fact", {"kind": "fact", "content": ""}),
    ])
    read = call(binary, path, [("recall_memory", {"query": "café", "limit": 3})])
    assert all("result" in x for x in [write[0], write[1], read[0], read[1]])
    assert "error" in write[-1], write[-1]
    lines = path.read_bytes()
    assert lines.count(b"\n") == 1
    assert json.loads(lines)["content"] == content
    assert "café" in str(read[-1]["result"])
    return write + read, lines


with tempfile.TemporaryDirectory(prefix="proteus-memory-witness-") as tmp:
    root = Path(tmp)
    first = run(Path(sys.argv[1]).resolve(), root)
    # Keep identical request coordinates; no state beyond this synthetic file.
    (root / "memory.jsonl").unlink()
    second = run(Path(sys.argv[2]).resolve(), root)
    assert first == second
    print(f"{len(first[0])} equal frames; {len(first[1])} equal persisted bytes")
