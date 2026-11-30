"""Compare selected Git releases with both tabs populated by synthetic data."""
import contextlib
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading


def main():
    suite, *packages = map(Path, sys.argv[1:])
    assert len(packages) == 2
    sys.path.insert(0, str(suite.resolve()))
    import wire

    normal_changes = wire.changes
    normal_log = wire.log
    files = 1000

    def changes():
        data = normal_changes()
        data["entries"].extend(
            {"path": f"fixture-{i:04}.rs", "original": None, "status": "modified",
             "staged": None, "unstaged": "modified", "added": 1, "deleted": 0,
             "revision": f"fixture:{i}"}
            for i in range(files)
        )
        return data

    def log():
        data = normal_log()
        data["entries"][-1]["parents"] = [f"{100:040x}"]
        for n in range(100, 161):
            data["entries"].append({
                "hash": f"{n:040x}", "short": f"{n:07x}",
                "parents": [f"{n + 1:040x}"] if n < 160 else [],
                "summary": f"История {n}", "author": "Fixture", "email": "fixture@example.com",
                "time": 1700000000 - n, "refs": [],
            })
        return data

    wire.changes = changes
    wire.log = log
    with contextlib.ExitStack() as stack:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), wire.Api)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.server_close)
        stack.callback(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"

        def capture(package):
            manifest = json.loads((package / "extension.json").read_text())
            messages = [
                {"type": "hello", **wire.hello_contract(manifest, None),
                 "workspace": "/workspace", "server": {"origin": origin, "token": "fixture"}},
                {"type": "render", "context": "fixture", "session_dir": "/session",
                 "surface": "panel", "view": "panel"},
                {"type": "action", "view": "panel", "action": "tab", "value": 1, "sequence": 1},
                {"type": "close", "view": "panel"},
            ]
            with tempfile.TemporaryDirectory() as home:
                run = subprocess.run(
                    manifest["command"], cwd=package, input=b"".join(
                        (json.dumps(message) + "\n").encode() for message in messages
                    ), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    env={**os.environ, "XDG_CONFIG_HOME": home}, timeout=15, check=True,
                )
            assert not run.stderr, run.stderr
            frames = [json.loads(line) for line in run.stdout.splitlines()]
            views = [frame for frame in frames if frame.get("view") == "panel"]
            assert len(views) == 2 and views[1].get("sequence") == 1
            for view in views:
                tabs = next(n["tabs"] for n in wire.walk(view["root"]) if n["type"] == "tabs")
                assert [tab["label"] for tab in tabs] == ["Changes", "History"]
                assert tabs[0]["count"] == files + 3
                tree = next(n for n in tabs[0]["children"] if n["type"] == "tree")
                labels = {row["label"] for row in tree["rows"]}
                assert {"fixture-0000.rs", "fixture-0999.rs"} <= labels
            logs = next(n["rows"] for n in wire.walk(views[1]["root"]) if n["type"] == "list")
            assert len(logs) == 64
            return run.stdout, len(frames)

        baseline, frames = capture(packages[0])
        candidate, _ = capture(packages[1])
        assert baseline == candidate
        assert not wire.WRITES
        print(f"{frames} exact raw frames, {len(baseline)} bytes, SHA256 {hashlib.sha256(baseline).hexdigest()}")


if __name__ == "__main__":
    main()
