#!/usr/bin/env python3
"""Probe exact Git Changes path and menu projection via the worker, read-only."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

package, fixture = map(lambda p: Path(p).resolve(), sys.argv[1:])
spec=importlib.util.spec_from_file_location("stock_wire", fixture)
wire=importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)

# Each basename is derived independently by Python's original rpartition.
paths=["", "plain.txt", "/", "/root", "folder/", "dir//leaf", " λ /file",
       "a\\b\\c", "📁/е́.ts", "path:with:colon", "a///", "//é", "a/f\nname"]
kinds=["untracked", "deleted", "renamed", "modified"]
inputs={}
for i,path in enumerate(paths):
    status=kinds[i%len(kinds)]
    inputs[path]={"path":path,"status":status,"original":["",None,"old/old-🧪","trailing/"][i%4],
        "staged":status if status!="untracked" and i%3!=1 else None, "unstaged":status,
        "added":i,"deleted":i%3}
def changes():
    data=stock_changes()
    data["entries"]=list(inputs.values())
    return data
stock_changes,wire.changes=wire.changes,changes
raw={}
class Capture:
    def __getattr__(self,name):
        return getattr(json,name)
    def loads(self,line,*args,**kwargs):
        message=json.loads(line,*args,**kwargs)
        if isinstance(message,dict) and message.get("type")=="view":
            raw[id(message)]=line.encode()
        return message
wire.json=Capture()
def rows(frame):
    if frame.get("view")!="panel":
        return []
    for node in wire.walk(frame.get("root",{})):
        if node.get("type")=="tree" and node.get("id")=="changes":
            return [r for r in node["rows"] if r.get("depth")==1]
    return []
def key(row):
    return row["id"].split(":",1)[1]
def check(current):
    assert set(map(key,current))==keys
    for row in current:
        path=key(row)
        entry=inputs[path]
        parent,_,name=path.rpartition("/")
        expected_detail=parent
        if entry["original"]:
            expected_detail=(parent+" ← "+entry["original"].rpartition("/")[2]).strip()
        assert (row["label"],row["detail"])==(name,expected_detail),row
        undo=row["menu"][1]
        if entry["status"]=="untracked":
            title=f"Удалить `{name}`?"
            assert undo["action"]=="trash"
        elif entry["status"]=="deleted":
            title=f"Восстановить `{name}`?"
            assert undo["action"]=="discard"
        else:
            title=f"Отменить изменения в `{name}`?"
            assert undo["action"]=="discard"
        assert undo["confirm"]["title"]==title and undo["value"]==[path],undo
        assert row["menu"][-1]["value"]==path, row
keys=set(inputs)
matched=[]
seen=0
with tempfile.TemporaryDirectory(prefix="git-path-projection-") as temp, wire.api_server() as api:
    wire.TEST_WIRE=Path(temp)
    for first in ["status","staging"]:
        proc=wire.Process(package,f"http://127.0.0.1:{api.server_port}")
        try:
            proc.send(dict(type="render",view="panel",surface="panel",session_dir="/session"))
            base=proc.wait(lambda m:len(rows(m))==len(paths))
            if first=="staging":
                proc.action("panel","group","staging",1)
                stage=proc.wait(lambda m:len(rows(m))>len(paths))
                proc.action("panel","group","status",2)
                base=proc.wait(lambda m:len(rows(m))==len(paths) and m.get("sequence")==2)
            else:
                proc.action("panel","group","staging",1)
                stage=proc.wait(lambda m:len(rows(m))>len(paths))
            for frame in ([base,stage] if first=="status" else [stage,base]):
                picked=rows(frame); check(picked); seen+=len(picked); matched.append(raw[id(frame)])
        finally:
            proc.close()
        raw.clear()
assert not wire.WRITES,wire.WRITES
payload=b"".join(matched)
print(json.dumps(dict(frames=len(matched),rows=seen,bytes=len(payload),sha256=sha256(payload).hexdigest(),
                      paths=len(paths),writes=len(wire.WRITES)),sort_keys=True))
