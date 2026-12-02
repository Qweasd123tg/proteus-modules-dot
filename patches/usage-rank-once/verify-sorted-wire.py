import copy
import importlib.util
import json
from pathlib import Path
import sys
import threading

source, package = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location("wire", source)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
base = wire.usage()["requests"][0]
requests = []
for index in range(65):
    request = copy.deepcopy(base)
    request["exchange_id"] = f"request-{index:03}"
    request["started_at_ms"] = 1000 + (index % 11) * 1000
    request["finished_at_ms"] = None if index % 3 == 0 else request["started_at_ms"] + 2000 * (index % 5)
    if index % 4 == 0:
        request["usage"] = None
        request["status"] = "error"
    elif index % 7 == 0:
        request["model"]["model"] = "custom"
    else:
        request["usage"]["input_tokens"] *= (index % 5) + 1
    requests.append(request)
wire.usage = lambda: {"session_id": "fixture", "revision": 1, "latest_turn_id": "turn-1", "requests": requests}
with wire.http.server.ThreadingHTTPServer(("127.0.0.1", 0), wire.Api) as server:
    loop = threading.Thread(target=server.serve_forever, daemon=True)
    loop.start()
    process = wire.Process(package, f"http://127.0.0.1:{server.server_port}")
    try:
        initial = process.render("page")
        assert any(node.get("action") == "request" for node in wire.walk(initial["root"]))
        actions = [("order", "cost"), ("page", 1), ("order", "tokens"), ("order", "newest"),
                   ("order", "longest"), ("query", "fixture request-0"), ("status", "problems"),
                   ("order", "oldest"), ("status", "missing")]
        for seq, (action, value) in enumerate(actions, 1):
            process.action("page", action, value, seq)
            frame = process.wait(lambda msg: msg.get("view") == "page" and msg.get("sequence") == seq)
            assert any(node.get("action") == "request" for node in wire.walk(frame["root"])), seq
    finally:
        process.close()
        server.shutdown()
        loop.join()
for frame in process.wire:
    print(json.dumps(frame, ensure_ascii=False))
