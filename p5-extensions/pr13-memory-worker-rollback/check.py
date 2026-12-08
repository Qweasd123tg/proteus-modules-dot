"""Check SQLite memory rollback through three cold, synthetic Core invocations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sqlite3
import subprocess
import tempfile
from contextlib import closing

PINS = {
    "core": "2ea6d7367e26ae8412d4b4473e66bf33c1b3ba2a704096573a2033760cbd0415",
    "reference": "1ae9af35977b10c6e132da9bf6fedde13b69088b15a8406f87f3298a4cba2b4c",
    "storage": "c66ad69ff2fc72712f609109e586f006872d5f46cbe20ec3fae00faaaa9c2a3d",
    "old_memory": "db9da817cb8fec8cd7477093ffbb6aa6cc5656843e659329f94b2497328f55d5",
    "new_memory": "a251d303b826226615e663952067008842ed4f8863ab995dee883984fe838de6",
    "runtime": "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
    "witness": "9914b3f89c50b6e49759ba8518920c2ff7c4300a28118098bb725066dd125821",
}

parser = argparse.ArgumentParser(description=__doc__)
for name in (*PINS, "output"):
    parser.add_argument("--"+name.replace("_", "-"), type=Path, required=True)
args = parser.parse_args()
if not __debug__:
    parser.error("run without Python optimization")
paths = {name: getattr(args, name).resolve(strict=True) for name in PINS}
for name, path in paths.items():
    assert path.is_file(), name
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == PINS[name], name
    if name not in {"runtime", "witness"}:
        assert os.access(path, os.X_OK), name

output = args.output.absolute()
assert not output.exists() and not output.is_symlink() and output.parent.is_dir()
assert min(shutil.disk_usage(output.parent).free, shutil.disk_usage("/tmp").free) >= 2 << 30
output.mkdir(mode=0o700)

query = "matrixabe066b5c8145791"
old = f"{query} A1"
new = f"{query} A2"

def profile(workspace, driver, memory):
    return {
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "tools": {"enabled": ["remember_fact"]},
        "modules": {
            "workflow": "state_fixture", "policy": "ask_write", "context": "simple",
            "session_storage": "jsonl",
        },
        "components": {
            "driver": {"command": "/usr/bin/python3", "args": ["-B", str(driver)],
                       "exports": {"workflow": {"state_fixture": {}}}},
            "ref": {"command": str(paths["reference"]),
                    "exports": {"policy": {"ask_write": {}}, "context": {"simple": {}},
                                "model": {"fake": {}}}},
            "storage": {"command": str(paths["storage"]), "exports": {"session_storage": {"jsonl": {}}}},
            "memory": {"command": str(memory), "cwd": str(workspace),
                       "exports": {"tool": {"sqlite_memory": {}}, "context_provider": {"sqlite_memory": {}}}},
        },
        "module_config": {
            "policy": {"ask_write": {"allow": ["remember_fact"], "ask_before": []}},
            "model": {"fake": {"implementation": "fake"}},
            "context": {"simple": {"memory_provider": "sqlite_memory", "max_search_results": 0}},
        },
    }

def cap():
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))

def launch(workspace, config, task):
    env = dict(PATH="/usr/bin:/bin", LANG="C", TMPDIR=str(workspace / "tmp"),
               **{k: str(workspace) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                                              "XDG_DATA_HOME", "XDG_STATE_HOME", "PROTEUS_HOME")})
    argv = [str(paths["core"]), "--config", str(config), "--cwd", str(workspace), "--new-session", task]
    with tempfile.TemporaryFile(dir=workspace / "tmp") as stream:
        process = subprocess.Popen(argv, cwd=workspace, env=env, stdin=subprocess.DEVNULL,
                                   stdout=stream, stderr=stream, start_new_session=True,
                                   preexec_fn=cap)
        try:
            code = process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise
        assert code == 0, code
        stream.seek(0)
        log = stream.read().decode("utf-8")
    rows = [json.loads(line[8:]) for line in log.splitlines() if line.startswith("WITNESS ")]
    assert rows and all(row == rows[0] for row in rows)
    return process.pid, rows[0]

def snapshot(database):
    assert database.is_file() and not database.is_symlink()
    assert not list(database.parent.glob("memory.sqlite-*"))
    payload = database.read_bytes()
    assert len(payload) >= 100 and payload[:16] == b"SQLite format 3\0"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True)) as con:
        markers = (con.execute("PRAGMA application_id").fetchone()[0],
                   con.execute("PRAGMA user_version").fetchone()[0])
        assert markers == (0, 0)
        rows = con.execute(
            "SELECT id, kind, content, metadata, created_at FROM memory_items ORDER BY id"
        ).fetchall()
    return markers, payload, rows

def check_rows(rows, expected):
    assert len(rows) == len(expected)
    for (rowid, kind, content, metadata, created_at), fact in zip(rows, expected, strict=True):
        assert rowid > 0 and kind == "fact" and content == fact
        assert json.loads(metadata) == {"scope": "fixture"} and created_at > 0

with tempfile.TemporaryDirectory(prefix="synthetic-", dir=output) as temp:
    t = Path(temp)
    workspace = t / "workspace"
    (workspace / "tmp").mkdir(parents=True)
    shutil.copyfile(paths["runtime"], t / "component_runtime.py")
    witness = t / "witness.py"
    shutil.copyfile(paths["witness"], witness)
    config = workspace / "profile.json"
    database = workspace / ".proteus/memory.sqlite"
    old_profile = profile(workspace, witness, paths["old_memory"])
    new_profile = profile(workspace, witness, paths["new_memory"])

    config.write_text(json.dumps(old_profile))
    assert not database.exists()
    pid1, evidence = launch(workspace, config, "store " + old)
    assert evidence == {"write": True}
    markers1, bytes1, rows1 = snapshot(database)
    check_rows(rows1, [old])

    config.write_text(json.dumps(new_profile))
    pid2, evidence = launch(workspace, config, "store " + new)
    assert evidence == {"write": True}
    markers2, bytes2, rows2 = snapshot(database)
    check_rows(rows2, [old, new])
    assert rows2[:1] == rows1 and bytes2 != bytes1

    config.write_text(json.dumps(old_profile))
    pid3, evidence = launch(workspace, config, query)
    markers3, bytes3, rows3 = snapshot(database)
    assert len({pid1, pid2, pid3}) == 3
    assert isinstance(evidence, list)
    expected = [{"content": v, "source": "memory:fact", "metadata": {"scope": "fixture"}}
                for v in (old, new)]
    assert sorted(evidence, key=lambda chunk: chunk["content"]) == expected
    assert bytes2 == bytes3 and rows2 == rows3

report = {
    "scope": "headless synthetic profile; existing SDK witness and ordinary context builder",
    "core_tree": "c67c5f8010688253f1b3a6f465aa3d97153e000d",
    "old_memory_tree": "c58948c578503aa45e2b53eea4f9cf6d4fac15cf",
    "new_memory_tree": "433439e1a19a661b72e4226a5137181c8618ef00",
    "artifact_sha256": PINS,
    "core_exits": [0, 0, 0],
    "core_processes_distinct": True,
    "sequence": ["old worker writes A1", "new worker writes A2", "old worker reads A1 and A2"],
    "database_header_at_each_shutdown": [markers1, markers2, markers3],
    "database_rows_at_each_shutdown": [len(rows1), len(rows2), len(rows3)],
    "old_row_unchanged_after_new_write": True,
    "database_has_no_sidecars_at_each_shutdown": True,
    "database_byte_unchanged_after_rollback_read": True,
    "synthetic_chunks": expected,
}
(output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
