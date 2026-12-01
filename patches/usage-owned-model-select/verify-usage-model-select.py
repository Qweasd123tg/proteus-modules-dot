"""Compare the real Usage model selector on a mixed-model synthetic session."""
import contextlib
import copy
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

stock_usage = wire.usage
def usage():
    snapshot = stock_usage()
    first = snapshot["requests"][0]
    models = ["gpt-6-astra","gpt-5.6-sol","unknown-fixture"]
    for i in range(2048):
        request = copy.deepcopy(first)
        request["exchange_id"] = f"fixture-{i}"
        request["turn_id"] = f"turn-{i // 9 + 2}"
        request["model"]["model"] = models[i % len(models)]
        if i % 7 == 0:
            request["usage"] = None
            request["status"] = "error"
        elif i % 11 == 0:
            request["usage"]["input_tokens"] = 300001
            request["usage"]["cache_creation_input_tokens"] = 200
        if i % 13 == 0:
            request["origin"] = "auxiliary"
        snapshot["requests"].append(request)
    return snapshot
wire.usage = usage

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
             "server":{"origin":origin,"token":"fixture"}},
            {"type":"render","context":"fixture","session_dir":"/session","surface":"page","view":"page"},
            {"type":"action","view":"page","action":"model","value":"fixture/gpt-6-astra","sequence":1},
            {"type":"close","view":"page"},
        ]
        with tempfile.TemporaryDirectory() as home:
            run = subprocess.run(
                manifest["command"], cwd=package,
                input=b"".join((json.dumps(message)+"\n").encode() for message in messages),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=True,
                env={**os.environ,"XDG_CONFIG_HOME":home},
            )
        assert not run.stderr, run.stderr
        frames = [json.loads(line) for line in run.stdout.splitlines()]
        views = [f for f in frames if f["type"] == "view" and f.get("view") == "page"]
        assert len(views) == 2 and views[1].get("sequence") == 1
        rows = [n for n in wire.walk(views[0]["root"]) if n["type"] == "table" and n["columns"][0] == "Model"]
        assert len(rows) == 1 and len(rows[0]["rows"]) == 3, rows
        assert not any(n["type"] == "table" and n["columns"][0] == "Model" for n in wire.walk(views[1]["root"]))
        def model_select(view):
            node, = [n for n in wire.walk(view["root"]) if n["type"] == "select" and n.get("id") == "model"]
            return node["options"]
        first, second = (model_select(view) for view in views)
        assert first[0] == {"label":"Все модели", "value":None, "selected":True}
        assert [o["value"] for o in second if o["selected"]] == ["fixture/gpt-6-astra"]
        assert [o["value"] for o in first] == [o["value"] for o in second]
        assert not wire.WRITES
        return run.stdout, len(frames)

    baseline, n = capture(old)
    candidate, _ = capture(new)
    assert baseline == candidate
    print(f"{n} byte-identical raw frames on 2049 requests, with and without grouping")
