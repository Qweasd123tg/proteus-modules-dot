"""Git section checkbox parity against an inert local HTTP fixture."""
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
base = wire.changes()
conflict = dict(base["entries"][0], path="conflict.txt", status="conflict",
                staged="conflict", unstaged=None)
base["entries"].append(conflict)
wire.changes = lambda: copy.deepcopy(base)

def expected(action, paths):
    return [(f"/workspace/{action}", {"session_dir": "/session", "paths": paths})]

with wire.http.server.ThreadingHTTPServer(("127.0.0.1",0),wire.Api) as server:
    loop=threading.Thread(target=server.serve_forever,daemon=True)
    loop.start()
    process=wire.Process(package,f"http://127.0.0.1:{server.server_port}")
    try:
        process.render("panel")
        cases = [
            ("tree", "tracked", expected("stage", ["sample.py","moved.py"])),
            ("tree", "new", expected("stage", ["docs/new.md"])),
            ("tree", "staged", []),
            ("tree", "conflicts", expected("unstage", ["conflict.txt"])),
            ("group", "staging", []),
            ("tree", "staged", expected("unstage", ["moved.py"])),
            ("tree", "unstaged", expected("stage", ["sample.py","docs/new.md","moved.py"])),
            ("tree", "tracked", []),
        ]
        for seq,(action,value,posts) in enumerate(cases,1):
            start=len(wire.WRITES)
            if action=="tree":
                value={"id":"section:"+value,"event":"check"}
            process.action("panel",action,value,seq)
            process.wait(lambda message:message.get("view")=="panel" and message.get("sequence")==seq)
            assert wire.WRITES[start:]==posts,(seq,wire.WRITES[start:])
    finally:
        process.close()
        server.shutdown()
        loop.join()
print(json.dumps({"frames":process.wire,"posts":wire.WRITES},ensure_ascii=False))
