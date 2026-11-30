#!/usr/bin/env python3
"""Compare native stdio response bytes with a fake model and disposable storage."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

before, after, fake, storage = [Path(arg).resolve(strict=True) for arg in sys.argv[1:]]
requests = [
    {"type": "history_summary", "id": "body"},
    {"type": "cancel", "id": "error", "target_id": "not-a-run"},
    {"type": "shutdown", "id": "empty"},
]
commands = "".join(json.dumps(request) + "\n" for request in requests)

def run(binary):
    with tempfile.TemporaryDirectory(prefix="proteus-stdio-envelope-") as td:
        home = Path(td)
        config = home / "config.toml"
        config.write_text(
            f"""[modules]
session_storage = "jsonl"

[components.test-model]
command = {json.dumps(str(fake))}
[components.test-model.exports.model.fake]
[module_config.model.fake]
implementation = "fake"

[components.test-storage]
command = {json.dumps(str(storage))}
[components.test-storage.exports.session_storage.jsonl]
"""
        )
        env = dict(os.environ, HOME=td, XDG_CONFIG_HOME=td,
                   XDG_DATA_HOME=td, XDG_STATE_HOME=td, XDG_CACHE_HOME=td)
        result = subprocess.run(
            [str(binary), "--config", str(config), "server", "stdio"],
            cwd=td, env=env, input=commands.encode(), capture_output=True, timeout=30,
        )
        assert result.returncode == 0, result.stderr.decode(errors="replace")
        return [line for line in result.stdout.splitlines() if json.loads(line)["type"] == "response"]

a, b = run(before), run(after)
assert a == b, (a, b)
by_id = {item["id"]: item for item in map(json.loads, a)}
assert len(a) == len(by_id) == 3, a
assert by_id["body"]["ok"] is True and by_id["body"]["output"] == {"messages": 0}, a
assert by_id["error"]["ok"] is False and by_id["error"]["error"], a
assert by_id["empty"]["ok"] is True and by_id["empty"]["output"] is None, a
print("3 native stdio response lines are byte-identical; body, failure and empty success")
