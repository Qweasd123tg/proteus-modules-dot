"""Compare probes on the actual independently packaged storage worker."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

FEATURE = "display_projection"
LOCATOR = {"session_id": "00000000-0000-0000-0000-000000000001",
           "key": "missing-session"}
SNAPSHOT = {"session": LOCATOR, "snapshot_id": "missing-snapshot",
            "revision": {"session_seq": 0, "history_revision": 0},
            "content_sha256": "0" * 64}


def run(binary, backend, negotiated, root):
    frames = []
    with subprocess.Popen([binary], cwd=root, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as child:
        def call(method, params, scoped=True):
            id_ = f"h:7:{len(frames)}"
            if scoped:
                params = {"export": {"slot": "session_storage", "module_id": backend},
                          "lineage": {"root_invocation_id": id_, "parent_invocation_id": None, "depth": 0},
                          "params": params}
            child.stdin.write((json.dumps({"jsonrpc": "2.0", "id": id_, "method": method,
                                           "params": params}) + "\n").encode())
            child.stdin.flush()
            frame = child.stdout.readline()
            response = json.loads(frame)
            assert response["id"] == id_, response
            frames.append(frame)
            return response
        try:
            init = call("initialize", {"protocol_version": "v3", "component_id": "storage-fixture",
                "exports": [{"slot": "session_storage", "module_id": backend, "contract_version": "v2",
                             "composition": "select_one", "module_config": {},
                             "host_features": [FEATURE] if negotiated else []}]}, scoped=False)
            assert init["result"]["exports"][0]["module_features"] == ([FEATURE] if negotiated else [])
            for op in ("read_records", "read_display_records"):
                response = call("execute", {"operation": op, "snapshot": SNAPSHOT,
                                            "after_seq": 0, "limit": 0})
                expected = ("invalid storage record page limit" if negotiated or op == "read_records"
                            else "projection")
                assert expected in response["error"]["message"], response
            for op in ("read_cache", "write_cache"):
                fields = {"value": {"text": "текст"}} if op == "write_cache" else {}
                response = call("execute", {"operation": op, "session": LOCATOR, "key": "../invalid",
                                            "source": SNAPSHOT, **fields})
                assert "invalid storage metadata key" in response["error"]["message"], response
            response = call("execute", {"operation": "write_cache", "session": LOCATOR,
                                       "key": "cache", "source": SNAPSHOT, "value": {"text": "текст"}})
            assert response["result"] == {"etag": None, "result": "cache_written"}, response
            child.stdin.close()
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    return frames


def main():
    before, after = (Path(arg).resolve() for arg in sys.argv[1:])
    with tempfile.TemporaryDirectory() as root:
        for backend in ("jsonl", "sqlite"):
            for mode in (False, True):
                previous = run(before, backend, mode, root)
                current = run(after, backend, mode, root)
                assert previous == current
                print(backend, mode, len(current), sha256(b"".join(current)).hexdigest())
        assert not list(Path(root).iterdir()), "no fixture should have materialized a session"


if __name__ == "__main__":
    main()
