"""Compare raw Analysis NDJSON from two selected release packages."""
import hashlib
import contextlib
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

    stock_fixture = wire.analysis
    large = "ab🚀\r\n" * 65_536
    assert len(large.encode()) == 524_288

    def fixture():
        data = stock_fixture()
        selected = data["selected"]
        selected["output"]["text"] = large
        selected["steps"][2]["data"]["result"]["output"] = large
        return data

    wire.analysis = fixture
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
                 "surface": "page", "view": "page"},
                {"type": "action", "view": "page", "action": "step", "value": 3, "sequence": 1},
                {"type": "close", "view": "page"},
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
            views = [frame for frame in frames if frame.get("view") == "page"]
            assert len(views) == 2 and views[1].get("sequence") == 1
            for view in views:
                code = [n for n in wire.walk(view["root"]) if n["type"] == "code"]
                assert any(block["text"] == large and block["height"] == 360
                           and block.get("wrap") is True for block in code)
                assert any(block.get("language") == "json" and "wrap" not in block for block in code)
            step = [n for n in wire.walk(views[1]["root"])
                    if n["type"] == "disclosure" and n["id"].endswith(":output")]
            assert len(step) >= 2 and all(node["open"] for node in step)
            return run.stdout, len(frames)

        baseline, frames = capture(packages[0])
        candidate, _ = capture(packages[1])
        assert baseline == candidate
        print(f"{frames} exact raw frames, {len(baseline)} bytes, SHA256 {hashlib.sha256(baseline).hexdigest()}")


if __name__ == "__main__":
    main()
