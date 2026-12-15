#!/usr/bin/env python3
"""Read-only Git extension fixture. Run with a staged git dir and fixture tests dir."""
import importlib.util,json,sys
from pathlib import Path
package=Path(sys.argv[1]).resolve()
spec=importlib.util.spec_from_file_location("standard_wire",Path(sys.argv[2]).resolve()/"wire.py")
w=importlib.util.module_from_spec(spec);assert spec.loader
spec.loader.exec_module(w)
old_changes=w.changes
paths=["sample.py","docs/new.md","moved.py","src/hello:world.rs","папка/α:β.rs","legacy:plain.txt","literal:staged:notes.md"]
def changes():
    data=old_changes()
    for p in paths[3:]:
        data["entries"].append({"path":p,"status":"modified","staged":"modified",
                          "unstaged":"modified","original":None,"revision":"fixture:"+p})
    return data
w.changes=changes
with w.api_server() as server:
    p=w.Process(package,f"http://127.0.0.1:{server.server_port}")
    try:
        def rows(m):
            return [r for node in w.walk(m.get("root",{})) if node["type"]=="tree"
                    and node.get("id")=="changes" for r in node["rows"]]
        def opened(typ):
            return p.wait(lambda m:m["type"]==typ)
        panel=p.render("panel",lambda m:any(r["id"]=="file:"+paths[3] for r in rows(m)))
        for key in ("file","staged","unstaged"):
            present={r["id"]:r for r in rows(panel)}
            if key=="file":
                assert all("file:"+path in present for path in paths)
            else:
                assert all(key+":"+path in present for path in paths[3:])
            print(json.dumps([key,[(r["id"],r.get("checked",None)) for r in rows(panel)]],ensure_ascii=False))
            if key=="file":
                p.action("panel","group","staging")
                panel=p.wait(lambda m:any(r["id"]=="staged:"+paths[3] for r in rows(m)))
        actions=[(key+":"+path,path) for key in ("file","staged","unstaged") for path in paths]
        # Older clients can send the bare path, including an unknown prefix.
        actions.extend((path,path) for path in paths)
        all_types=[]
        for seq,(row,path) in enumerate(actions,1):
            p.action("panel","tree",{"id":row,"event":"open"},sequence=seq+3)
            m=opened("open_document")
            assert m["argument"]==path+" · diff",(m,path)
            all_types.append(m)
        assert not w.WRITES,w.WRITES
        print(json.dumps(all_types,ensure_ascii=False,separators=(",",":")))
    finally:
        p.close()
