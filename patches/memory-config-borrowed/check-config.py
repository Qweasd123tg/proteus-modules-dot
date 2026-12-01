"""Compare actual worker initialization replies for the same inert configs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def init(binary, cwd, module, config):
    request = {
        "jsonrpc": "2.0", "id": "h:7:0", "method": "initialize",
        "params": {
            "protocol_version": "v3", "component_id": "memory-fixture",
            "exports": [{
                "slot": "tool", "module_id": module, "contract_version": "v7",
                "composition": "ordered_many", "module_config": config, "host_features": [],
            }],
        },
    }
    child = subprocess.run([binary], input=json.dumps(request).encode() + b"\n", cwd=cwd,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    lines = child.stdout.splitlines()
    if lines:
        assert len(lines) == 1, child
        reply = json.loads(lines[0])
        assert reply["id"] == "h:7:0", child
    else:
        assert child.returncode != 0 and child.stderr, child
    return (child.returncode, child.stdout, child.stderr)


def main(old, new):
    old, new = Path(old).resolve(), Path(new).resolve()
    cases = [
        ("defaults", {}, True),
        ("relative", {"path": "store/данные.db"}, True),
        ("nested", {"path": {"alias": "store"}}, False),
        ("null-path", {"path": None}, False),
        ("array-path", {"path": ["store"]}, False),
        ("number-path", {"path": 37}, False),
        ("bool-path", {"path": True}, False),
        ("unknown", {"unrecognized": ["雪"] * 16384}, False),
        ("unknown-with-path", {"path": "alt.db", "z": 100, "a": {}}, False),
        ("top-null", None, None),
        ("top-bool", True, False),
        ("top-string", "path", False),
        ("top-list", ["memory.db"], None),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for module, name in [("jsonl_memory", "proteus-memory-pack-module"),
                             ("sqlite_memory", "proteus-sqlite-memory-module")]:
            output = hashlib.sha256()
            outcomes = {}
            for idx, (label, config, expectation) in enumerate(cases):
                cwd = Path(tmp) / name / str(idx)
                cwd.mkdir(parents=True)
                before = init(old / name, cwd, module, config)
                after = init(new / name, cwd, module, config)
                assert before == after, (module, label, before, after)
                reply = json.loads(after[1]) if after[1] else {}
                ok = "result" in reply
                if expectation is not None:
                    assert ok == expectation, (module, label, reply)
                if not ok and label in {"nested", "unknown", "null-path"}:
                    diagnostic = reply.get("error", {}).get("message", after[2].decode())
                    assert "memory config" in diagnostic, after
                output.update(after[1])
                output.update(after[2])
                outcomes[label] = "ok" if ok else "error"
            print(module, len(cases), output.hexdigest(), outcomes)


if __name__ == "__main__":
    main(*sys.argv[1:])
