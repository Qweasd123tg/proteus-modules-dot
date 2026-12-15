#!/usr/bin/env python3
"""Exact Markdown worker packets for the two prose emission branches."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

bin = Path(sys.argv[1]).resolve()
launcher = Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None
tick = chr(96)*3
hello = {"type":"hello","protocol":1,"features":[
    "widgets.rich_text.inlines.v1","surfaces.content.v1","widgets.rich_text.v1",
    "widgets.content.v1","widgets.code_embedded.v1","surfaces.preview.v1",
]}
inputs = [hello]
witnesses = []
def push(view, source, *, revision, children=(), prose=False, cap=False):
    inputs.append({
        "type":"render","context":"prose-fixture","session_dir":"/prose-fixture",
        "surface":"content","view":view,"content":{
            "language":"text/markdown","source":source,"source_revision":revision,
            "context":{"languages":["mermaid","latex"]},
        }})
    witnesses.append((view,revision,children,prose,cap))
def fence(payload):
    return f'{tick}mermaid\n{payload}{tick}\n'

# Missing prose, adjacent fenced blocks, final empty render, and preserved EOF.
for i,source in enumerate([""," ","\n\n","\u00a0","\r\n\t"]):
    push("empty",source,revision=i+1)
first="A --> 🧪\n"
second="C --> D\n"
for i,source in enumerate([fence(first),fence(first)+fence(second),fence(first), ""]):
    expected=(first,second) if i==1 else (first,) if i<3 else ()
    push("adjacent",source,revision=i+1,children=expected)

# Prose cut before a fence, unretained text before/after it, repeat and edit.
for i,(left,nl) in enumerate([(1535,"\n"),(1536,"\n"),(1537,"\n"),
                               (1536,"\r"),(1537,"\r\n"),(2048,"\r\n")]):
    para="p"+"λ"*((left-2)//2)+"Z"*((left-2)%2)+"q"
    assert len(para.encode())==left
    certain=nl*2+"warm-tail-🧪"
    part = para+nl*2+"**Middle** "+nl+nl
    code = fence(first)
    for r,source in enumerate([para,part,part+code,part+code+certain,part+code+certain,
                               "🪶 "+part+code+certain, part+code],1):
        expected=(first,) if r>=3 else ()
        push(f"boundary-{i}",source,revision=r,children=expected,prose=True)

linked="Read [docs] in this fixture.\n\n"
for i,ext in enumerate(["one","two","three"]):
    definition=f"[docs]: https://example.invalid/{ext}\n"
    push("reference",linked+fence(first)+"\n"+linked+definition,
         revision=i+1,children=(first,),prose=True)

def text_blocks(n):
    return "".join(f"long-block-{i:03d} "+("λz"*570)+" suffix end.\n\n" for i in range(n))
for i,n in enumerate([126,127,128,129,130,131,133,134]):
    source=text_blocks(n)+fence(second)+"\n"+"final marker"
    push("capped",source,revision=i+1,children=(second,),prose=True,cap=True)
push("capped","short replacement.",revision=9,prose=True)
inputs.append({"type":"close","view":"capped"})
push("capped",fence(second),revision=10,children=(second,))

def walk(root):
    yield root
    for child in root.get("children",[]):
        yield from walk(child)

encoded=b"".join((json.dumps(p,ensure_ascii=False,separators=(",",":"))+"\n").encode() for p in inputs)
command = [launcher, bin] if launcher else [bin]
result=subprocess.run(command,input=encoded,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=True)
maxrss_kib = None
if launcher:
    maxrss_kib = int(result.stderr.strip())
    assert maxrss_kib>0
else:
    assert not result.stderr,result.stderr
frames=result.stdout.splitlines()
assert len(frames)==len(witnesses),(len(frames),len(witnesses))
cap_counts=[]
id_count=0
for frame,(view,revision,children,prose,cap) in zip(frames,witnesses):
    obj=json.loads(frame)
    assert (obj["type"],obj["view"],obj["source_revision"])==("view",view,revision), (view,obj)
    nodes=list(walk(obj["root"]))
    out=tuple(n["source"] for n in nodes if n["type"]=="content")
    assert out==children,(view,revision,out,children)
    ids=[n["id"] for n in nodes if n["type"]=="rich_text"]
    assert len(set(ids))==len(ids),(view,revision,ids)
    if prose:
        assert ids,(view,revision)
    if cap:
        cap_counts.append(len(ids))
        assert 120<=len(ids)<=132,(revision,len(ids))
    id_count += len(ids)
report = dict(frames=len(frames),rich_text_nodes=id_count,capped=cap_counts,
              bytes=len(result.stdout),sha256=hashlib.sha256(result.stdout).hexdigest())
if maxrss_kib is not None:
    print(maxrss_kib, file=sys.stderr)
print(json.dumps(report,sort_keys=True))
