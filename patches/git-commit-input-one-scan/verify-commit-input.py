"""Compare Git panel state and emitted POST bodies using only a dummy HTTP server."""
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
modified, new, renamed = base["entries"]
conflict = dict(modified, path="conflict.txt", status="conflict", unstaged="conflict")
staged = dict(modified, staged="modified", unstaged=None)
default = "Введите сообщение коммита"
scenarios = [
    ([modified, new], "", "Обновить sample.py", ("Обновить sample.py", True)),
    ([modified, new, renamed], "", "Обновить moved.py", ("Обновить moved.py", False)),
    ([staged, renamed], "", default, None),
    ([modified, new], "  ", "Обновить sample.py", None),
    ([modified, new], "  manual text  ", "Обновить sample.py", ("  manual text  ", True)),
    ([staged, conflict], "manual", default, None),
    ([staged, dict(conflict, unstaged=None)], "", default, None),
]
with wire.http.server.ThreadingHTTPServer(("127.0.0.1",0),wire.Api) as server:
    loop=threading.Thread(target=server.serve_forever,daemon=True)
    loop.start()
    try:
        for entries, typed, placeholder, expected in scenarios:
            wire.changes=lambda: dict(copy.deepcopy(base),entries=copy.deepcopy(entries))
            process=wire.Process(package,f"http://127.0.0.1:{server.server_port}")
            try:
                frame=process.render("panel")
                editor=next(node for node in wire.walk(frame["root"]) if node.get("id")=="message")
                assert editor["placeholder"]==placeholder, editor
                start=len(wire.WRITES)
                process.action("panel","commit",typed)
                process.wait(lambda message:message.get("view")=="panel" and message.get("sequence")==1)
                posts=wire.WRITES[start:]
                assert posts==([] if expected is None else [
                    ("/workspace/commit",{"session_dir":"/session","message":expected[0],"amend":False,
                                          "signoff":False,"no_verify":False,"all_tracked":expected[1]})
                ]),posts
            finally:
                process.close()
            print(json.dumps({"frames":process.wire,"posts":posts},ensure_ascii=False))
    finally:
        server.shutdown()
        loop.join()
