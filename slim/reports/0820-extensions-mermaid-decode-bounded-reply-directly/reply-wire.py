"""Exercise the built Rust worker with a controlled, local Node reply fixture."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

NODE=r"""
import {createInterface} from "node:readline";
import {appendFileSync} from "node:fs";
import {setTimeout as wait} from "node:timers/promises";
appendFileSync("workers.txt", process.pid+"\n");
const send = (body) => new Promise(resolve => process.stdout.write(body, resolve));
const input = createInterface({input:process.stdin});
const cap = 2*1024*1024 + 64*1024;
for await (const line of input) {
  const {source} = JSON.parse(line);
  const common = {ok:true,svg:"<svg><!-- Привет 🦀 --></svg>",width:1,height:4096};
  if (source === "bad-json") { await send("[\n"); continue; }
  if (source === "unclosed") { await send('{"ok":true}'); process.exit(0); }
  if (source === "bad-shape") { await send(JSON.stringify({...common,width:"1"})+"\n"); continue; }
  if (["exact-size", "over-size"].includes(source)) {
    const reply = JSON.stringify(common);
    const gap = cap - Buffer.byteLength(reply) - 1 + Number(source === "over-size");
    await send(reply + " ".repeat(gap) + "\n");
    continue;
  }
  if (source === "split") {
    common.svg = "<svg><!--" + "ф".repeat(12288) + "--></svg>";
    const chars = Buffer.from(JSON.stringify(common)+"\r\n");
    for (let i=0; i<chars.length; i+=129) {
      await send(chars.subarray(i,i+129));
      if (i === 0) await wait(2);
    }
  } else {
    await send(JSON.stringify(common)+"\n");
  }
}
"""
program=Path(sys.argv[1]).resolve()

def encode(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()+b"\n"

def scene(source,view,seq,context="a"):
    return {"type":"render","context":context,"session_dir":f"/{context}","view":view,
            "surface":"content",
            "content":{"language":"mermaid","source":source,"source_revision":seq}}

features=["surfaces.content.v1","surfaces.preview.v1","widgets.svg.v1"]
inputs=[{"type":"hello","protocol":1,"features":features,"workspace":"/synthetic"}]
for context in ("a","b"):
    inputs.append({"type":"context","context":context,"session_dir":f"/{context}","workspace":"/synthetic"})
expected=[]
cases=[
 ("short",None),("short",None),("split",None),("exact-size",None),
 ("over-size","Mermaid worker response is too large"),
 ("fresh-a",None),("bad-json","EOF while parsing a list"),
 ("bad-shape","Mermaid width is missing"),
 ("unclosed","Mermaid worker closed its output"),("fresh-b",None)]
for rev,(source,error) in enumerate(cases,1):
    context="a" if rev%2 else "b"
    view=f"view-{rev}"
    inputs.append(scene(source,view,rev,context))
    expected.append((rev,context,view,source,error))
for rev,context,view,_,_ in expected:
    inputs.append({"type":"close","view":view,"context":context,"session_dir":f"/{context}"})
inputs.append(scene("fresh-b","reopen",len(expected)+1))
expected.append((len(expected)+1,"a","reopen","fresh-b",None))

with tempfile.TemporaryDirectory(prefix="mermaid-reply-fixture-") as temporary:
    tmp=Path(temporary)
    (tmp/"worker.mjs").write_text(NODE)
    result=subprocess.run([program],cwd=tmp,input=b"".join(map(encode,inputs)),
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25,check=True)
    assert not result.stderr,result.stderr
    rows=result.stdout.splitlines()
    assert len(rows)==len(expected),(len(rows),len(expected))
    for raw,(rev,context,view,source,error) in zip(rows,expected):
        frame=json.loads(raw)
        assert (frame["view"],frame["session_dir"],frame["source_revision"])==(view,f"/{context}",rev),frame
        if error:
            assert frame["type"]=="content_error" and error in frame["error"],frame
            continue
        assert frame["type"]=="view" and frame["root"]["type"]=="svg",frame
        root=frame["root"]
        assert (root["width"],root["height"])==(1.,4096.),root
        wanted="<svg><!--"+("ф"*12288 if source=="split" else " Привет 🦀 ")+"--></svg>"
        assert root["source"]==wanted,(root["source"][:200],root["source"][-200:])
    pids=[int(pid) for pid in (tmp/"workers.txt").read_text().splitlines()]
    assert len(pids)==len(set(pids))==6,pids
    assert all(not (Path("/proc")/str(pid)).exists() for pid in pids),pids
    print(json.dumps({"inputs":len(inputs),"frames":len(rows),
                      "refusals":sum(bool(c[-1]) for c in expected),"retired_children":len(pids),
                      "bytes":len(result.stdout),"sha256":hashlib.sha256(result.stdout).hexdigest()},
                     sort_keys=True))
