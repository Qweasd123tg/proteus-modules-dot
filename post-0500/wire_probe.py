#!/usr/bin/env python3
"""Measure serialized request/response volume of the stock Markdown executable."""
import json
from pathlib import Path
import subprocess
import sys

def frame(msg):
    return (json.dumps(msg,ensure_ascii=False,separators=(",",":"))+"\n").encode()

def run(binary, n):
    line = "let value = source.iter().filter_map(|row| row.get(0)).collect::<Vec<_>>();\n"
    head = "# Synthetic streaming reply\n\n```rust\n" + line * (n // len(line)) + "```\n\nTail:"
    part = " five"
    features = ["surfaces.content.v1", "widgets.rich_text.v1", "widgets.rich_text.inlines.v1", "widgets.content.v1", "widgets.code_embedded.v1"]
    args = (binary,)
    rows=[]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        proc.stdin.write(frame(dict(type="hello",protocol=1,workspace="/fixture",features=features)))
        for j in range(65):
            text = head + part * j
            request = frame(dict(type="render", context="wire", surface="content", view="same-view", session_dir="/fixture", content=dict(language="text/markdown",source=text,source_revision=j,context=dict(languages=[]))))
            proc.stdin.write(request)
            proc.stdin.flush()
            response = proc.stdout.readline()
            obj = json.loads(response)
            assert obj["source_revision"] == j and obj["view"] == "same-view", obj.get("type")
            nodes = obj["root"]["children"]
            assert nodes[1]["type"] == "code" and nodes[1]["text"] == line * (n // len(line))
            assert nodes[2]["html"] == ("<p>Tail:" + part*j + "</p>")
            rows.append(dict(revision=j, request=len(request), reply=len(response), source=len(text.encode())))
        proc.stdin.close()
        assert proc.wait(timeout=20)==0
    tail=rows[1:]
    return dict(initial_source=rows[0]["source"], added=len((part*64).encode()), frames=len(tail),
        total_request=sum(x["request"] for x in tail), total_reply=sum(x["reply"] for x in tail), first_frame=rows[0])

if __name__ == "__main__":
    print(json.dumps([run(sys.argv[1], n) for n in [4096,16384,65536]],indent=2))
