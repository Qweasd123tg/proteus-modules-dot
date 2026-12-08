"""One positive rollover of the ordinary memory context provider, on synthetic data."""
import argparse
from pathlib import Path
import hashlib
import json
import os
import resource
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile

PINS = {
    "core": "2ea6d7367e26ae8412d4b4473e66bf33c1b3ba2a704096573a2033760cbd0415",
    "reference": "1ae9af35977b10c6e132da9bf6fedde13b69088b15a8406f87f3298a4cba2b4c",
    "storage": "c66ad69ff2fc72712f609109e586f006872d5f46cbe20ec3fae00faaaa9c2a3d",
    "old_memory": "db9da817cb8fec8cd7477093ffbb6aa6cc5656843e659329f94b2497328f55d5",
    "new_memory": "a251d303b826226615e663952067008842ed4f8863ab995dee883984fe838de6",
    "runtime": "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
    "witness": "bb2429e1de1d9639e8f45b46a1a51756aa3fb8962fde464d7d33efd18ad8281d",
}
parser = argparse.ArgumentParser(description=__doc__)
for name in PINS:
    parser.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
assert __debug__ and not args.output.exists() and not args.output.is_symlink()
assert shutil.disk_usage(args.output.parent).free >= (2 << 30)
assert shutil.disk_usage("/tmp").free >= (2 << 30)
args.output.mkdir(mode=0o700)
RESULT = args.output.resolve()
PATHS = {name: getattr(args, name).resolve(strict=True) for name in PINS}
for name, path in PATHS.items():
    assert path.is_file()
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == PINS[name], name
    if name not in ("runtime", "witness"):
        assert os.access(path, os.X_OK), name

query = "matrixab5e25a64b6de301"
content = f"{query} A"
expected = [{"content": content, "source": "memory:fact", "metadata": {"scope": "fixture"}}]

def profile(ws, driver, memory):
    return {
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "tools": {"enabled": ["remember_fact"]},
        "modules": {
            "workflow": "state_fixture",
            "policy": "ask_write",
            "context": "simple",
            "session_storage": "jsonl",
        },
        "components": {
            "driver": {"command": "/usr/bin/python3", "args": ["-B", str(driver)],
                       "exports": {"workflow": {"state_fixture": {}}}},
            "ref": {"command": str(PATHS["reference"]),
                    "exports": {"policy": {"ask_write": {}}, "context": {"simple": {}},
                                "model": {"fake": {}}}},
            "storage": {"command": str(PATHS["storage"]), "exports": {"session_storage": {"jsonl": {}}}},
            "memory": {"command": str(memory), "cwd": str(ws),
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

def launch(ws, config, task, label):
    path = RESULT / f"{label}.log"
    env = dict(PATH="/usr/bin:/bin", LANG="C", TMPDIR=str(ws / "tmp"),
               **{k: str(ws) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                                     "XDG_DATA_HOME", "XDG_STATE_HOME", "PROTEUS_HOME")})
    argv = [str(PATHS["core"]), "--config", str(config), "--cwd", str(ws), "--new-session", task]
    with path.open("xb") as stream:
        process = subprocess.Popen(argv, cwd=ws, env=env, stdin=subprocess.DEVNULL,
                                   stdout=stream, stderr=stream, start_new_session=True, preexec_fn=cap)
        try:
            result = process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
    log = path.read_text()
    assert result == 0, (label, result, log[-1600:])
    rows = [json.loads(line[len("WITNESS "):]) for line in log.splitlines() if line.startswith("WITNESS ")]
    assert rows and all(row == rows[0] for row in rows), (label, log[-1600:])
    return rows[0], process.pid

def snapshot(db):
    assert db.is_file() and not db.is_symlink()
    assert not list(db.parent.glob("memory.sqlite-*"))
    payload = db.read_bytes()
    assert len(payload) >= 100 and payload[:16] == b"SQLite format 3\0"
    with sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1", uri=True) as connection:
        markers = tuple(connection.execute(f"PRAGMA {p}").fetchone()[0]
                        for p in ("application_id", "user_version"))
        assert markers == (0, 0)
        rows = connection.execute("SELECT id, kind, content, metadata, created_at FROM memory_items").fetchall()
        assert len(rows) == 1
        rowid, kind, text, meta, _ = rows[0]
        assert rowid > 0 and kind == "fact" and text == content and json.loads(meta) == {"scope": "fixture"}
    return payload, rows

with tempfile.TemporaryDirectory(prefix="synthetic-", dir=RESULT) as temp:
    t = Path(temp)
    ws = t / "workspace"
    ws.mkdir()
    (ws / "tmp").mkdir()
    shutil.copyfile(PATHS["runtime"], t / "component_runtime.py")
    driver = t / "witness.py"
    shutil.copyfile(PATHS["witness"], driver)
    config = ws / "profile.json"
    before = profile(ws, driver, PATHS["old_memory"])
    after = profile(ws, driver, PATHS["new_memory"])
    config.write_text(json.dumps(before))
    db = ws / ".proteus/memory.sqlite"
    assert not db.exists()
    wrote, old_pid = launch(ws, config, "store " + content, "01-write")
    assert wrote == {"write": True}
    initial, old_row = snapshot(db)
    config.write_text(json.dumps(after))
    observed, new_pid = launch(ws, config, query, "02-read")
    assert old_pid != new_pid and observed == expected
    final, new_row = snapshot(db)
    assert initial == final and old_row == new_row
    doc = {
        "scope": "two fresh headless Core CLI processes; existing SDK witness, builtin fake model, ordinary context builder",
        "core_tree": "c67c5f8010688253f1b3a6f465aa3d97153e000d",
        "before_memory_tree": "c58948c578503aa45e2b53eea4f9cf6d4fac15cf",
        "after_memory_tree": "433439e1a19a661b72e4226a5137181c8618ef00",
        "artifact_sha256": PINS,
        "core_exits": [0, 0],
        "core_processes_distinct": True,
        "header_markers_before_after": [[0, 0], [0, 0]],
        "before_sha256": hashlib.sha256(initial).hexdigest(),
        "after_sha256": hashlib.sha256(final).hexdigest(),
        "rows_with_id_and_time_unchanged": True,
        "closed_file_no_sidecars": True,
        "context_chunk": observed[0],
    }
(RESULT / "result.json").write_text(json.dumps(doc, indent=2) + "\n")
print(json.dumps(doc, indent=2))
