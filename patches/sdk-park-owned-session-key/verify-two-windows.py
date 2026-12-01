"""Compare real Git extension frames when switching two local fixture sessions."""
import contextlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

suite, old, new = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
sys.path.insert(0, str(suite))
import wire

with contextlib.ExitStack() as cleanup:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), wire.Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    cleanup.callback(server.server_close)
    cleanup.callback(server.shutdown)
    origin = f"http://127.0.0.1:{server.server_port}"

    def capture(package):
        manifest = json.loads((package / "extension.json").read_text())
        messages = [
            {"type":"hello", **wire.hello_contract(manifest, None), "workspace":"/workspace",
             "server":{"origin":origin, "token":"fixture"}},
            {"type":"context","context":"left","workspace":"/workspace","session_dir":"/session"},
            {"type":"render","context":"left","session_dir":"/session","surface":"panel","view":"panel-left"},
            {"type":"context","context":"right","workspace":"/workspace","session_dir":"/other"},
            {"type":"render","context":"right","session_dir":"/other","surface":"panel","view":"panel-right"},
            {"type":"action","view":"panel-left","action":"tab","value":1,"sequence":1},
            {"type":"close","view":"panel-right"},
            {"type":"close","view":"panel-left"},
        ]
        with tempfile.TemporaryDirectory() as home:
            run = subprocess.run(
                manifest["command"], cwd=package,
                input=b"".join((json.dumps(message)+"\n").encode() for message in messages),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=True,
                env={**os.environ, "XDG_CONFIG_HOME":home},
            )
        assert not run.stderr, run.stderr
        frames = [json.loads(line) for line in run.stdout.splitlines()]
        views = [frame for frame in frames if frame["type"] == "view" and frame.get("view") in
                 ("panel-left","panel-right")]
        assert [(f["view"], f["session_dir"]) for f in views] == [
            ("panel-left","/session"), ("panel-right","/other"), ("panel-left","/session"),
        ], [(f["view"], f["session_dir"]) for f in views]
        assert views[-1].get("sequence") == 1
        assert not wire.WRITES
        return run.stdout, len(frames)

    baseline, n = capture(old)
    candidate, _ = capture(new)
    assert baseline == candidate
    print(f"{n} byte-identical frames for the two-window session switch")
