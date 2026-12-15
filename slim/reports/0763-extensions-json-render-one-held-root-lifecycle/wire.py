#!/usr/bin/env python3
"""Wire comparison: independent preview and content mounts on a real worker."""
import hashlib,itertools,json,subprocess,sys
from pathlib import Path

EXE,MANIFEST=map(Path,sys.argv[1:3])
FEATURES=json.loads(MANIFEST.read_bytes())["required_features"]
SOURCE=('''<svg width="24" height="8"><text>α</text></svg>''',
        '''<svg width="24" height="8"><text>β</text></svg>''',
        '''<svg viewBox="0 0 32 16"><text>δ</text></svg>''')
TABLE=json.dumps({"type":"table","columns":["x"],"rows":[["y"]],"filterable":True})
scores=[]
for supports_filter,reverse in itertools.product((False,True),repeat=2):
    features=FEATURES+(["widgets.table.filterable.v1"] if supports_filter else [])
    inputs=[dict(type="hello",protocol=1,workspace="/fixture",features=features)]
    expected=[]
    def show(view, kind="preview", source=None, session="/fixture"):
        msg=dict(type="render",context="local",view=view,
                 session_dir=None if kind=="preview" else session,
                 surface="preview" if kind=="preview" else "content")
        if kind!="preview":
            msg["content"]=dict(language=kind,source=source,source_revision=len(inputs),context={})
        inputs.append(msg)
        expected.append(msg)
    def close(view):
        inputs.append(dict(type="close",view=view))
    values=SOURCE if not reverse else SOURCE[::-1]
    for i in range(24):
        a,b,c=values[i%3:]+values[:i%3]
        show("p")
        show("a","svg",a)
        show("p2")
        show("same","svg",a)
        show("bad","svg","  ")
        show("again","svg",a)
        show("a","svg",b)
        show("p2","svg",b)
        show("again")
        show("b","svg",c)
        show("table","json-render",TABLE)
        show("table","svg",c)
        show("table","json-render",TABLE)
        close("table");close("b");close("p2");close("a");close("same");close("bad")
        close("again");close("p")
        show("p","svg",a,session="/other")
        show("a")
        show("a","svg",a,session="/other")
        close("p");close("a")
    raw=subprocess.run([str(EXE.resolve())],
          input="".join(json.dumps(item,ensure_ascii=False)+"\n" for item in inputs).encode(),
          capture_output=True,check=True,timeout=20).stdout
    rows=[json.loads(line) for line in raw.splitlines()]
    for request in expected:
        content=request.get("content")
        candidates=[m for m in rows if m["view"]==request["view"] and m["session_dir"]==request["session_dir"] and m["source_revision"]==(content["source_revision"] if content else None)]
        assert candidates, request
        response=candidates[-1]
        if not content:
            assert response["type"]=="view" and response["root"]["type"]=="stack" and response["root"]["children"][1]["type"]=="bar_chart",response
            continue
        assert response["source_revision"]==content["source_revision"],response
        if content["source"]=="  ":
            assert response["type"]=="content_error",response
        elif content["language"]=="svg":
            assert response["type"]=="view" and response["root"]["type"]=="svg",response
            assert response["root"]["source"]==content["source"],response
            assert (response["root"]["width"],response["root"]["height"])==(
              (32.,16.) if "viewBox" in content["source"] else (24.,8.)),response
        else:
            assert response["type"]=="view" and response["root"]["type"]=="table",response
            assert (response["root"].get("filterable") is True)==supports_filter,response
    scores.append((len(inputs),len(rows),len(raw),hashlib.sha256(raw).hexdigest()))
print(*scores,sep="\n")
