"""Run packaged Mermaid extensions against identical changes, including closure and failed rebinds."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

frames=[]
expected=[]
def send(kind,**fields):
    frames.append(dict(type=kind,**fields))
def address(view):
    lane=view%3
    return dict(context=f"window-{lane}",session_dir=f"/session-{lane}",view=f"diagram-{view}")
def close(view):
    send("close",**address(view))
def draw(view,diagram,style=0):
    source,language=f"flowchart LR\n A[Старт {diagram}]-->B[Готово]", "mermaid"
    if diagram == -1: source="unsupported synthetic diagram"
    if diagram == -2: source="x"*50_001
    if diagram == -3: language="text"
    if diagram == -4: source=""
    color=["#ff3322","#99aa00","#eeeeee"][style]
    rev=len(expected)+1
    expected.append((address(view),rev,diagram,style))
    send("render",surface="content",**address(view),content=dict(language=language,source=source,
         source_revision=rev, context={"theme":{"foreground":color,"background":"#112233",
           "muted":"#999999","border":"#555555","accent":"#99aaff","danger":"#ff9999",
           "surface":"#222222","surface_alt":"#333333","font_family":"sans-serif","font_family_mono":"monospace"}}))

send("hello",protocol=1,workspace="/fixture",
     features=["surfaces.content.v1","widgets.svg.v1","surfaces.preview.v1"])
for i in range(3):
    a=address(i)
    send("context",context=a["context"],session_dir=a["session_dir"],workspace="/fixture")
for i in range(32): draw(i,0)
for i in range(1,10): draw(i+31,i)
for i in range(32,41): close(i)
# Only mounts of the evicted first entry remain.
for i in range(32): draw(i,i%2)
for i in range(32): draw(i,1-i%2)
for i in range(32): close(i)
for i in range(3):
    for j in range(16):
        draw(j,j%4,i)
        draw(j,j%4,i)
    for j in range(16): draw(j,(j+1)%4,i)
    for j in range(4): draw(j,-j-1)
    for j in range(4): draw(j,(j+1)%4,i)
    for j in range(16): close(j)
draw(0,0)
close(0)
draw(0,0)

def run(path):
    pkg=Path(path).resolve()
    stream="".join(json.dumps(m,ensure_ascii=False,separators=(",",":"))+"\n" for m in frames).encode()
    process=subprocess.run([pkg/"bin/mermaid-render"],cwd=pkg,input=stream,capture_output=True,
                           timeout=40,check=True)
    assert not process.stderr,process.stderr[:400]
    replies=process.stdout.splitlines()
    assert len(replies)==len(expected),(len(replies),len(expected))
    roots={}
    for row,(addr,rev,diagram,style) in zip(replies,expected):
        answer=json.loads(row)
        assert answer["view"]==addr["view"] and answer["session_dir"]==addr["session_dir"]
        assert answer["source_revision"]==rev,(rev,answer)
        if diagram<0:
            assert answer["type"]=="content_error" and answer["error"]
        else:
            assert answer["type"]=="view" and answer["root"]["type"]=="svg", (rev,answer)
            svg=answer["root"]["source"]
            assert f"Старт {diagram}" in svg
            assert roots.setdefault((diagram,style),answer["root"])==answer["root"]
    assert len({roots[(0,i)]["source"] for i in range(3)})==3
    return process.stdout

assert len(sys.argv)>1
baseline=run(sys.argv[1])
for arg in sys.argv[2:]:
    assert baseline==run(arg),arg
print(len(frames),len(expected),sum(d<0 for _,_,d,_ in expected),
      len(baseline),hashlib.sha256(baseline).hexdigest())
