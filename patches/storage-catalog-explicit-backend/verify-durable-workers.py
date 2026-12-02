"""Compare old/new real storage workers on synthetic catalogs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


class Worker:
    def __init__(self, binary, backend, cwd):
        self.backend = backend
        self.seq = 0
        self.process = subprocess.Popen([binary], cwd=cwd, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE)
        self.call("initialize", {
            "protocol_version": "v3", "component_id": "fixture",
            "exports": [{"slot": "session_storage", "module_id": backend,
                         "contract_version": "v2", "composition": "select_one",
                         "module_config": {}, "host_features": ["display_projection"]}],
        })

    def call(self, method, params):
        key = f"h:7:{self.seq}"
        self.seq += 1
        if method != "initialize":
            params = {"export": {"slot": "session_storage", "module_id": self.backend},
                      "lineage": {"root_invocation_id": key, "parent_invocation_id": None, "depth": 0},
                      "params": params}
        message = {"jsonrpc": "2.0", "id": key, "method": method, "params": params}
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()
        response = json.loads(self.process.stdout.readline())
        assert response["id"] == key and "result" in response, response
        return response["result"]

    def execute(self, operation, **params):
        return self.call("execute", {"operation": operation, **params})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.process.stdin.close()
        try:
            assert self.process.wait(timeout=10) == 0
        finally:
            if self.process.poll() is None:
                self.process.kill()



def signature(index):
    stat = index.stat()
    return stat.st_ino, stat.st_mtime_ns, index.read_bytes()


def catalog(binary, backend, root, workspace):
    with Worker(binary, backend, root) as worker:
        reply = worker.execute("list", config_root=str(root), workspace_path=str(workspace), audit=False)
    assert len(reply["sessions"]) == 1, reply
    assert reply["sessions"][0]["message_count"] == 1, reply
    return reply


def verify(previous, current):
    for backend in ("jsonl", "sqlite"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace"
            workspace.mkdir()
            with Worker(previous, backend, root) as worker:
                d = worker.execute("create", config_root=str(root), workspace_path=str(workspace),
                                   session_id="10000000-0000-4000-8000-000000000000", parent_session_id=None)["descriptor"]
                writer = worker.execute("acquire_writer", session=d["session"])
                lease = writer["lease"]
                worker.execute("commit", commit={
                    "lease": lease, "operation_id": "20000000-0000-4000-8000-000000000000",
                    "expected": writer["revision"], "timestamp_ms": 42,
                    "attribution": {"execution_id": None, "thread_id": "30000000-0000-4000-8000-000000000000", "turn_id": None},
                    "entry": {"kind": "history_mutated", "payload": {
                        "previous_revision": 0, "new_revision": 1, "mutation": "append",
                        "messages": [{"id": "40000000-0000-4000-8000-000000000000", "role": "User", "phase": None,
                                      "parts": [{"part_id": "50000000-0000-4000-8000-000000000000",
                                                 "provenance": "user", "scope": "conversation",
                                                 "payload": {"Text": {"text": "projection fixture"}}}],
                                      "name": None, "tool_call_id": None, "metadata": None}],
                        "compaction": None, "tool_results": [],
                    }},
                })
                worker.execute("release_writer", lease=lease)
            journal = Path(d["record_location"])
            canonical = journal.read_bytes()
            index = Path(d["local_path"]) / ".storage-catalog-v1.json"
            index.unlink(missing_ok=True)
            original = catalog(previous, backend, root, workspace)
            old_stamp = signature(index)
            assert catalog(current, backend, root, workspace) == original
            assert signature(index) == old_stamp, "candidate rewrote a valid old index"
            index.unlink()
            assert catalog(current, backend, root, workspace) == original
            new_stamp = signature(index)
            assert new_stamp[2] == old_stamp[2], "v1 encoding or source proof changed"
            assert catalog(previous, backend, root, workspace) == original
            assert signature(index) == new_stamp, "baseline rewrote a valid new index"
            assert journal.read_bytes() == canonical
            print(f"{backend}: four equal list replies, bidirectional v1 hit, canonical file unchanged")


if __name__ == "__main__":
    verify(*(Path(arg).resolve() for arg in sys.argv[1:]))
