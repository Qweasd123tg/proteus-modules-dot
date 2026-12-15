#!/usr/bin/env python3
"""Exercise the real JSON Render route, byte limits, view rebinds and fallback."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys

program, manifest = map(lambda x:Path(x).resolve(), sys.argv[1:])
base_features=json.loads(manifest.read_bytes())["required_features"]


def packet(message):
    return json.dumps(message,ensure_ascii=False,separators=(",",":")).encode()+b"\n"


LIMIT=256*1024
A='<svg width="24" height="8"><!--а 🧭--></svg>'
B='<svg viewBox="0 0 32 16"><!--б λ--></svg>'
SVG_PREFIX='<svg width="24" height="8"><!--'
SVG_SUFFIX='--></svg>'
GAP=LIMIT-len((SVG_PREFIX+SVG_SUFFIX).encode())
EXACT_SVG=SVG_PREFIX+"α"*(GAP//2)+"x"*(GAP%2)+SVG_SUFFIX
assert len(EXACT_SVG.encode())==LIMIT
TABLE={"type":"table","columns":["A"],"rows":[["Данные"]],"filterable":True}
TABLE_TEXT=packet(TABLE).decode().rstrip("\n")
EXACT_TABLE=TABLE_TEXT+" "*(LIMIT-len(TABLE_TEXT.encode()))
assert len(EXACT_TABLE.encode())==LIMIT
NAMED=packet({"root":"root","elements":{"root":{"type":"Table",
            "props":{"columns":["A"],"rows":[["Данные"]],"filterable":True}}}}).decode()
TOO_LARGE="visualization source exceeds 256 KiB"


def generate(filter_,reverse):
    features=list(base_features)
    if filter_:
        features.append("widgets.table.filterable.v1")
    messages=[{"type":"hello","protocol":1,"workspace":"/fixture","features":features}]
    expected=[]
    def show(view,language,source,out,session="/primary"):
        rev=len(messages)
        address={"context":"fixture","session_dir":session,"view":view}
        content={"language":language,"source":source,"source_revision":rev,"context":{}}
        messages.append({"type":"render","surface":"content",**address,"content":content})
        expected.append((view,session,rev,out))
    def preview(view):
        messages.append({"type":"render","surface":"preview","context":"fixture",
                         "view":view,"session_dir":None})
        expected.append((view,None,None,("preview",None)))
    def close(view):
        messages.append({"type":"close","view":view})
    a,b=(B,A) if reverse else (A,B)
    a_dims=(32,16) if reverse else (24,8)
    b_dims=(24,8) if reverse else (32,16)
    preview("main")
    show("main","svg",a,("svg",(a,a_dims)))
    show("same","svg",a,("svg",(a,a_dims)))
    show("bad","svg","\u2003\t\r\n",("error","svg source is empty"))
    show("main","svg",a,("svg",(a,a_dims)))
    show("same","svg",b,("svg",(b,b_dims)))
    show("switch","svg",a,("svg",(a,a_dims)),"/secondary")
    show("switch","json-render",TABLE_TEXT,("table",None),"/secondary")
    show("switch","json-render",NAMED,("table",None),"/secondary")
    show("switch","svg",a,("svg",(a,a_dims)),"/secondary")
    close("switch")
    show("sizes","svg",EXACT_SVG,("svg",(EXACT_SVG,(24,8))))
    show("sizes","svg",EXACT_SVG+"x",("error",TOO_LARGE))
    show("sizes","svg",EXACT_SVG+"🌊",("error",TOO_LARGE))
    close("sizes")
    show("sizes","json-render",EXACT_TABLE,("table",None))
    show("sizes","json-render",EXACT_TABLE+" ",("error",TOO_LARGE))
    show("bad","json-render","{",("error","invalid json-render source"))
    show("bad","json-render",TABLE_TEXT.replace('true','"string"'),("error","filterable must be a boolean"))
    for lang in ("SVG","plain","html","text/markdown"):
        show("bad",lang,"{{not a widget}}",("error",
             "unsupported visualization language "+json.dumps(lang)))
        show("bad",lang," "*LIMIT,("error","unsupported visualization language "+json.dumps(lang)))
        show("bad",lang," "*(LIMIT+1),("error",TOO_LARGE))
    preview("main")
    show("main","json-render",TABLE_TEXT,("table",None))
    show("main","svg",b,("svg",(b,b_dims)))
    close("main")
    close("same")
    close("bad")
    close("sizes")
    show("again","svg",a,("svg",(a,a_dims)))
    preview("again")
    return messages,expected


def drive(filter_,reverse):
    inputs,expected=generate(filter_,reverse)
    result=subprocess.run([program],input=b"".join(map(packet,inputs)),check=True,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25)
    assert not result.stderr,result.stderr
    rows=result.stdout.splitlines()
    # The SDK can remount the still-open views when a fixture switches
    # session. Check those extra frames too, using their view and revision.
    required={(view,session,rev) for view,session,rev,_ in expected}
    by_source={(view,rev):out for view,_,rev,out in expected}
    observed=set()
    refusals=0
    for line in rows:
        frame=json.loads(line)
        view,session,rev=(frame.get("view"),frame.get("session_dir"),frame.get("source_revision"))
        observed.add((view,session,rev))
        assert session in (None,"/primary","/secondary"),str(frame)[:500]
        kind,want=by_source[(view,rev)]
        if kind=="error":
            assert frame["type"]=="content_error" and frame["error"]==want,(want,str(frame)[:600])
            refusals+=1
            continue
        assert frame["type"]=="view",str(frame)[:600]
        root=frame["root"]
        if kind=="preview":
            assert root["type"]=="stack" and root["children"][2]["type"]=="table",root
            assert "filterable" not in root["children"][2],root
        elif kind=="svg":
            assert root["type"]=="svg" and root["source"]==want[0],str(frame)[:600]
            assert (root["width"],root["height"])==want[1],str(frame)[:600]
        else:
            assert root["type"]=="table" and (root.get("filterable") is True)==filter_,root
            assert root["rows"]==[["Данные"]],root
    assert required <= observed, required - observed
    return len(rows),refusals,result.stdout


output=b""
frames=errors=0
for case in itertools.product([False,True],repeat=2):
    frame_count,error_count,stdout=drive(*case)
    frames+=frame_count
    errors+=error_count
    output+=stdout
print(json.dumps(dict(frames=frames,errors=errors,bytes=len(output),
                      sha256=hashlib.sha256(output).hexdigest()),sort_keys=True))
