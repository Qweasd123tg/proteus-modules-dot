import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile

def run(binary, db):
    init = {
        "protocol_version": "v3", "component_id": "sqlite-memory-fixture",
        "exports": [
            {"slot": slot, "module_id": "sqlite_memory", "contract_version": version,
             "composition": "ordered_many", "module_config": {"path": str(db)}, "host_features": []}
            for slot, version in [("context_provider", "v4"), ("tool", "v7")]
        ],
    }
    skills = {"disabled": [], "packages": []}
    attr = {"execution_id": "00000000-0000-0000-0000-000000000001", "agent": None}
    with subprocess.Popen([str(binary)], bufsize=1, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) as worker:
        responses = {}
        seq = 0
        def call(label, method, params, slot=None):
            nonlocal seq
            ident = f"h:1:{seq}"
            seq += 1
            if slot:
                params = {"export": {"slot": slot, "module_id": "sqlite_memory"},
                          "lineage": {"root_invocation_id": ident, "parent_invocation_id": None, "depth": 0},
                          "params": params}
            worker.stdin.write(json.dumps({"jsonrpc": "2.0", "id": ident, "method": method, "params": params}) + "\n")
            worker.stdin.flush()
            raw = worker.stdout.readline()
            if not raw:
                raise RuntimeError(worker.stderr.read())
            received = json.loads(raw)
            assert received["id"] == ident, received
            responses[label] = received
            return received

        call("init", "initialize", init)
        with sqlite3.connect(db) as dbconn:
            dbconn.executemany(
                "INSERT INTO memory_items (kind,content,metadata,created_at) VALUES (?,?,?,0)",
                [("fact", "prefers dark theme", '{"source":"seed","nested":[true,0,"é"]}'),
                 ("preference", "larger font", '{"line":"a\\nb"}')])
        def provide(label, query):
            return call(label, "provide",
                        {"input": {"provider_id": "sqlite_memory", "task": {"text": "probe", "cwd": "/tmp"},
                                   "metadata": query}, "attribution": attr, "skills": skills},
                        "context_provider")
        def search(label, text, limit=10):
            return provide(label, {"text": text, "limit": limit})
        def chunks(label):
            return responses[label]["result"]["result"]
        search("recent", "")
        search("fts", "dark")
        search("zero", "dark", 0)
        search("literal", "dark\x00theme")
        provide("invalid_query", {"text": "dark", "limit": "1"})
        call("tool_recall", "invoke", {"call": {"id": "tool-1", "name": "recall_memory",
              "args": {"query": "dark", "limit": 1}, "surface": "function", "raw_arguments": None},
              "cwd": "/tmp", "attribution": attr, "skills": skills}, "tool")
        assert [v["content"] for v in chunks("recent")] == ["larger font", "prefers dark theme"]
        assert [v["content"] for v in chunks("fts")] == ["prefers dark theme"]
        assert [v["content"] for v in chunks("literal")] == ["prefers dark theme"]
        assert chunks("zero") == []
        assert "invalid memory provider query" in str(responses["invalid_query"]["error"])
        assert "prefers dark theme" in str(responses["tool_recall"]["result"])
        with sqlite3.connect(db) as dbconn:
            dbconn.execute("UPDATE memory_items SET metadata='bogus' WHERE content LIKE '%dark%'")
        search("corrupt_metadata", "dark")
        assert "Conversion error" in str(responses["corrupt_metadata"]["error"])
        with sqlite3.connect(db) as dbconn:
            dbconn.execute("UPDATE memory_items SET metadata=? WHERE content LIKE '%dark%'",
                           ("["*126+"null"+"]"*126,))
        search("historical_depth_rejection", "dark")
        assert "recursion limit" in str(responses["historical_depth_rejection"]["error"])
        worker.stdin.close()
        assert worker.wait(timeout=6) == 0, worker.stderr.read()
        return responses

with tempfile.TemporaryDirectory(prefix="proteus-sqlite-synthetic-") as path:
    path = Path(path)
    old, new = [run(Path("bins", variant).resolve(), path / f"{variant}.db")
                for variant in ("base", "final")]
    assert old == new, [(k,old[k],new[k]) for k in old if old[k]!=new[k]]
    print(f"{len(old)} equivalent production-worker frames: {', '.join(old)}")
