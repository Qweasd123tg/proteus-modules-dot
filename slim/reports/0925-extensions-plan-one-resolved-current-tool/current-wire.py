#!/usr/bin/env python3
"""Exact actual worker frames for Current Plan: two render orders, no app-server reads."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

fixture, package = map(lambda value: Path(value).resolve(),sys.argv[1:])
spec = importlib.util.spec_from_file_location("stock_plan_wire",fixture)
wire=importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(wire)
raw={}
class Capture:
    def __getattr__(self,name):
        return getattr(json,name)
    def loads(self,text,*args,**kwargs):
        value=json.loads(text,*args,**kwargs)
        if isinstance(value,dict) and value.get("type") in {"badge","view"}:
            raw[id(value)]=text.rstrip("\n").encode()+b"\n"
        return value
wire.json=Capture()
class NoReads(wire.Api):
    def do_GET(self):
        wire.READS.append(self.path)
        self.send_error(501)
    def do_POST(self):
        wire.WRITES.append(self.path)
        self.send_error(501)
wire.Api=NoReads

def update(label, status="done", effective=None):
    rows=[] if label is None else [
        {"step":label,"status":"completed"},
        {"step":label+" →","status":"pending"},
    ]
    tool=dict(name="update_plan",status=status,args={"plan":rows})
    if effective is not None:
        tool["effective_args"]=effective
    return {"role":"assistant","tool":tool}

def state(running):
    value=wire.state()
    value["execution"]["active"]={"run_id":"local-fixture"} if running else None
    return value

frames=[]
with tempfile.TemporaryDirectory(prefix="plan-current-") as tmp, wire.api_server() as http:
    wire.TEST_WIRE=Path(tmp)
    for order in [("badge","popup"),("popup","badge")]:
        process=wire.Process(package,f"http://127.0.0.1:{http.server_port}")
        session="/session"
        ids={view:f"{index}-{view}" for index,view in enumerate(order)}
        def send(kind,**rest):
            process.send(dict(type=kind,context="fixture",session_dir=session,**rest))
        def next_frame(view):
            typ="badge" if view=="badge" else "view"
            message=process.wait(lambda frame:frame.get("view")==ids[view] and frame.get("type")==typ)
            assert message["session_dir"]==session
            frames.append(raw[id(message)])
            return message
        def mount(view):
            send("render",surface=view,view=ids[view])
            return next_frame(view)
        def assert_views(items, texts=(), summary=None):
            badge=items["badge"]
            assert badge["hidden"]== (summary is None),badge
            assert badge["title"]==(summary or "План"),badge
            assert not badge["lines"],badge
            popup=items["popup"]
            actual=[node["text"] for node in wire.walk(popup["root"]) if node.get("type")=="text"]
            assert actual==list(texts), (actual,texts,popup)
        def redraw(texts=(),summary=None):
            assert_views({view:next_frame(view) for view in order}, texts, summary)
        def snapshot(entries,running=False):
            send("session_snapshot",state=state(running),entries=entries)
        def activity(running):
            send("session_update",update={"type":"state","state":state(running)})
        def splice(start,removed,rows):
            send("session_update",update=dict(type="entries",start=start,removed=removed,entries=rows))
        user={"role":"user"}
        saved=update("Подтверждено")
        live=update("Черновик 🧪","running")
        rejected=update("Отменено","denied")
        try:
            send("context",workspace="/fixture",window_visual={"revision":1,"preferences":{}})
            snapshot([user,saved,live],True)
            assert_views({view:mount(view) for view in order}, ("Черновик 🧪","Черновик 🧪 →"),"План 1/2")
            activity(False)
            redraw(("Подтверждено","Подтверждено →"),"План 1/2")
            activity(True)
            redraw(("Черновик 🧪","Черновик 🧪 →"),"План 1/2")
            encoded=json.dumps({"plan":[{"step":"После коррекции ã","status":"in_progress"}]},ensure_ascii=False)
            splice(2,1,[update("Игнорировать исходный","done",encoded)])
            redraw(("После коррекции ã",),"План 0/1")
            activity(False)
            redraw(("После коррекции ã",),"План 0/1")
            splice(2,1,[update("Команда очищает","done",{"plan":[]})])
            redraw()
            snapshot([saved,user,rejected])
            redraw()
            splice(2,1,[saved])
            redraw(("Подтверждено","Подтверждено →"),"План 1/2")
            snapshot([user,update("Закрыто","done",{"plan":[{"step":"Готово","status":"completed"}]})],True)
            redraw(("Готово",),"План 1/1")
            activity(False)
            redraw()
            # Readdress the two widgets after replacing the full journal.
            snapshot([])
            redraw()
            for view in order:
                process.send({"type":"close","view":ids[view]})
        finally:
            process.close()
        assert not any(f.get("type") in {"set_session","set_visual_preferences","open_document","content_error"}
                       for f in process.wire)
        raw.clear()
assert not wire.READS and not wire.WRITES,(wire.READS,wire.WRITES)
output=b"".join(frames)
print(json.dumps(dict(frames=len(frames),bytes=len(output), sha256=hashlib.sha256(output).hexdigest(),
                      reads=len(wire.READS),writes=len(wire.WRITES)),sort_keys=True))
