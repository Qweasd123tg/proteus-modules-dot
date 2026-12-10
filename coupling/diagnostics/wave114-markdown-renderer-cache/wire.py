import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys

def msg(view, source, context=None, language="markdown"):
    d = {"type":"render","context":"fixture","view":view,"surface":"content",
         "content":{"language":language,"source":source}}
    if context is not None:
        d["content"]["context"] = context
    return d

langs=[
    None,{},{'languages':42},{'languages':[]},
    {'languages':[False,"json-render","tex","mermaid","md",{}]},
    {'languages':["markdown","latex","tex","svg","mermaid"]},
    {'languages':["mermaid","tex","latex","json-render"]},
]
sources=[
    "Сначала обычный **текст**.", "Сначала обычный **текст**.",
    "Сначала обычный **текст**. Затем $x^2$.", "Сначала обычный **текст**. Затем $x^2$.",
    "Block\r\n\r\n```mermaid\r\ngraph TD;\r\n```\r\n\r\nTail.",
    "Block\r\n\r\n```mermaid\r\ngraph TD;\r\n```\r\n\r\nTail. More.",
    "Block\r\n\r\n```mermaid\r\ngraph TD;\r\n```\r\n\r\nTail. More.",
    "```md\n# Literal title\n```",
]
msgs=[{"type":"hello","protocol":4,"features":[]}]
for i,(context,src) in enumerate(itertools.product(langs,sources)):
    view="live" if i%3 else "side"
    msgs.append(msg(view,src,context))
msgs += [
    {"type":"close","context":"fixture","view":"live"},
    msg("live",sources[2],langs[5]),
    msg("live",sources[2],langs[5],"text/plain"),
    msg("live",sources[2],langs[5]),
    {"type":"render","context":"fixture","view":"preview","surface":"preview"},
]
data=("\n".join(json.dumps(m,ensure_ascii=False) for m in msgs)+"\n").encode()
variants=sys.argv[1:] or ["baseline","verify","stack-base","stack-verify"]
for variant in variants:
    result=subprocess.run(["bin/"+variant+"-render"],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,check=True)
    assert not result.stderr, result.stderr
    Path(variant,"native-wire.ndjson").write_bytes(result.stdout)
    output=list(map(json.loads,result.stdout.splitlines()))
    expected=[m["view"] for m in msgs if m["type"]=="render"]
    assert len(output)==len(expected), (variant,len(output),len(expected))
    assert [m["view"] for m in output] == expected
    assert all(p["type"]=="view" for p in output), (variant,output)
    assert b'"language":"mermaid"' in result.stdout and b'"language":"tex"' in result.stdout and b'"language":"latex"' in result.stdout
    print(variant,len(output),hashlib.sha256(result.stdout).hexdigest())
if len(variants)==4:
    for a,b in (variants[:2], variants[2:]):
        assert Path(a,"native-wire.ndjson").read_bytes()==Path(b,"native-wire.ndjson").read_bytes(),(a,b)
