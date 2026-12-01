"""Compare installed Analysis processes using the Extensions wire fixture."""
import http.server
import importlib.util
from pathlib import Path
import sys
import threading

fixture, before, after = (Path(arg).resolve() for arg in sys.argv[1:])
spec = importlib.util.spec_from_file_location("wire", fixture)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
stock_analysis = wire.analysis

def run(package, origin, visible_selected):
    def data():
        report = stock_analysis()
        report["selected"]["turn_id"] = "fixture-selected"
        report["turns"] = [
            {"turn_id": "fixture-selected" if number in (1, 2) or (visible_selected and number == 205)
             else f"turn-{number}", "number":number,"status":"success",
             "prompt_preview":"Synthetic task","started_at_ms":1000*number}
            for number in range(1,206)
        ]
        return report

    def check(response, limit):
        turns = [node for node in wire.walk(response["root"])
                 if node.get("type") == "button" and node.get("action") == "turn"]
        numbers = [int(node["label"].split()[-1]) for node in turns]
        assert numbers == list(range(205,205-limit,-1)) + ([] if visible_selected else [2,1]), numbers
        selected = [n for n,node in zip(numbers,turns) if node.get("selected")]
        assert selected == ([205] if visible_selected else [2,1]), selected

    wire.analysis = data
    process = wire.Process(package, origin)
    try:
        check(process.render("page"), 8)
        for i, limit in enumerate((200,8),1):
            process.action("page","all-turns",None,sequence=i)
            check(process.wait(lambda m: m.get("view")=="page" and m.get("sequence")==i),limit)
    finally:
        process.close()
    return process.wire

with http.server.ThreadingHTTPServer(("127.0.0.1",0), wire.Api) as server:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for visible_selected in (False,True):
            a,b = [run(root/"analysis",f"http://127.0.0.1:{server.server_port}",visible_selected)
                   for root in (before,after)]
            assert a==b
            print("visible selection:",visible_selected,"matching decoded frames:",len(b))
    finally:
        server.shutdown()
        thread.join()
