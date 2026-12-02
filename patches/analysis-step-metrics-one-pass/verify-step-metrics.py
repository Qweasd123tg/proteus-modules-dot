"""Compare rendered Analysis totals and navigation through the production wire."""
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
report = wire.analysis()
patterns = report["selected"]["steps"]
steps = []
for i in range(480):
    step = copy.deepcopy(patterns[i % 4])
    step["sequence"] = i + 1
    if i % 16 == 4:
        step["data"]["failure"] = {"message": "synthetic model failure"}
        step["data"]["response"] = None
    elif i % 16 == 8:
        step["data"]["response"] = None
    elif i % 12 == 6:
        step["data"]["result"] = None
    steps.append(step)
report["selected"]["steps"] = steps
wire.analysis = lambda: report

def check(frame):
    metrics = {node.get("label"): node.get("value") for node in wire.walk(frame["root"])
               if node.get("type") == "metric"}
    assert metrics["Запросы модели"] == "120", metrics
    assert metrics["Tools"] == "120", metrics
    assert metrics["Ошибки шагов"] == "150", metrics
    assert metrics["Без результата"] == "70", metrics

with wire.http.server.ThreadingHTTPServer(("127.0.0.1", 0), wire.Api) as server:
    loop = threading.Thread(target=server.serve_forever, daemon=True)
    loop.start()
    process = wire.Process(package, f"http://127.0.0.1:{server.server_port}")
    try:
        check(process.render("page"))
        actions = [("kind", "tool"), ("problems", True), ("query", "probe"), ("step", 7),
                   ("kind", "compaction"), ("problems", False), ("query", "")]
        for seq, (action, value) in enumerate(actions, 1):
            process.action("page", action, value, seq)
            check(process.wait(lambda msg: msg.get("view") == "page" and msg.get("sequence") == seq))
    finally:
        process.close()
        server.shutdown()
        loop.join()
for frame in process.wire:
    print(json.dumps(frame, ensure_ascii=False))
