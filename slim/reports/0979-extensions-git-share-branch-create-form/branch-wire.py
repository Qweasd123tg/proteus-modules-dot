#!/usr/bin/env python3
"""Exact read-only branch controls in both Git UI surfaces against loopback fixtures."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit

package, fixture = [Path(p).resolve() for p in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("stock_git_wire", fixture)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
branches = [None, {}, {"name": "main"}, {"name": "ветка-🧪"}, {"name": "main"}]
catalogs = (
    {"current":"main", "branches":branches, "truncated":False},
    {"current":None, "branches":[], "truncated":False},
    {"branches":[{"name":f"branch-{i}"} for i in range(65)], "truncated":True},
)
active = None
scoped = []
class Api(wire.Api):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/workspace/branches":
            return super().do_GET()
        assert self.headers.get("Authorization") == "Bearer fixture"
        scoped.append(url.query)
        out=json.dumps(active).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)
    def do_POST(self):
        wire.WRITES.append(self.path)
        self.send_error(501)
wire.Api=Api
raw={}
class Capture:
    def __getattr__(self, name):
        return getattr(json,name)
    def loads(self,line,*args,**kwargs):
        data=json.loads(line,*args,**kwargs)
        if isinstance(data,dict) and data.get("type")=="view":
            raw[id(data)]=line.encode()
        return data
wire.json=Capture()
frames=[]
expected_form={"title":"Новая ветка","placeholder":"Имя ветки","ok":"Создать"}
with tempfile.TemporaryDirectory(prefix="git-branch-form-") as temp, wire.api_server() as api:
    wire.TEST_WIRE=Path(temp)
    for active in catalogs:
        for order in [("panel","popup"),("popup","panel")]:
            start=len(scoped)
            proc=wire.Process(package,f"http://127.0.0.1:{api.server_port}")
            try:
                for surface in order:
                    proc.send(dict(type="render",view=surface,surface=surface,session_dir="/session"))
                    def control(frame):
                        if frame.get("view") != surface:
                            return None
                        return next((node for widget in wire.walk(frame.get("root", {}))
                                     for node in [widget,*widget.get("items",[])]
                                     if node.get("action") == "create_branch"),None)
                    frame=proc.wait(control)
                    branch=control(frame)
                    expected={"label":"New Branch…","action":"create_branch","icon":"git-branch-plus","prompt":expected_form}
                    if surface=="panel":
                        expected["separated"] = True
                        assert "variant" not in branch
                    else:
                        expected |= {"variant":"ghost","type":"button","value":None}
                        assert "separated" not in branch
                    assert branch==expected, branch
                    frames.append(raw[id(frame)])
            finally:
                proc.close()
            assert scoped[start:]==["session_dir=%2Fsession"], scoped[start:]
            assert not any(m.get("type") in {"set_session","open_document","set_visual_preferences"} for m in proc.wire)
            raw.clear()
assert not wire.WRITES
payload=b"".join(frames)
print(json.dumps(dict(frames=len(frames),bytes=len(payload),sha256=sha256(payload).hexdigest(),
    branch_reads=len(scoped), writes=len(wire.WRITES)),sort_keys=True))
