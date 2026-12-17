#!/usr/bin/env python3
"""Offline accounting of suffix transmission for the fixture, using real worker output.
This never sends a new frame shape to the worker. It is a model, not a protocol."""
import json
import subprocess
import sys
from wire_probe import frame

def compact(message, before):
    """Represent a change to one string field from the existing frame."""
    key, suffix_field = ("content", "source") if "content" in message else ("root", "children")
    prev = before[key][suffix_field]
    curr = message[key][suffix_field]
    retain = 0
    for old_item, new_item in zip(prev, curr):
        if old_item != new_item:
            break
        retain += 1
    # This fixture uses Unicode codepoints on strings, not transport byte offsets.
    # Production would have to specify byte offsets and safe chunk/revision handling.
    root = {k: v for k, v in message[key].items() if k != suffix_field}
    envelope = {k: v for k, v in message.items() if k != key}
    rev = before.get("source_revision", before.get("content", {}).get("source_revision"))
    return dict(envelope=envelope, record=root, base=rev, keep=retain, tail=curr[retain:])

def expand(patch, current, key, field):
    revision = current.get("source_revision", current.get("content", {}).get("source_revision"))
    if revision != patch["base"]:
        raise ValueError("wrong base revision")
    return {**patch["envelope"], key: {**patch["record"], field:
        current[key][field][:patch["keep"]] + patch["tail"]}}

def run(binary):
    features = ["surfaces.content.v1","widgets.rich_text.v1","widgets.rich_text.inlines.v1","widgets.content.v1","widgets.code_embedded.v1"]
    rust = "let value = source.iter().filter_map(|row| row.get(0)).collect::<Vec<_>>();\n"
    middle = rust * (65536 // len(rust))
    sources = ["# Synthetic streaming reply\n\n```rust\n" + middle + "```\n\nTail:" + " five" * j for j in range(65)]
    # Same-view early correction forces both directions to carry new data.
    sources += [sources[-1].replace("let value =", "let corrected_value =", 1)]
    totals={k:0 for k in ("stock_request","stock_reply","model_request","model_reply")}
    prior_request = prior_reply = None
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        p.stdin.write(frame(dict(type="hello",protocol=1,workspace="/fixture",features=features)))
        for j, source in enumerate(sources):
            req=dict(type="render",context="wire",surface="content",view="same-view",session_dir="/fixture",content=dict(language="text/markdown",source=source,source_revision=j,context=dict(languages=[])))
            request=frame(req)
            p.stdin.write(request); p.stdin.flush()
            reply=p.stdout.readline()
            out=json.loads(reply)
            assert out["source_revision"]==j and out["view"]=="same-view"
            if j:
                compact_req=compact(req,prior_request)
                compact_out=compact(out,prior_reply)
                assert expand(compact_req,prior_request,"content","source")==req
                assert expand(compact_out,prior_reply,"root","children")==out
                for compact_msg, current, key, field in [(compact_req,req,"content","source"),(compact_out,out,"root","children")]:
                    try:
                        expand(compact_msg,current,key,field)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("stale base unexpectedly accepted")
                counts=dict(stock_request=len(request),stock_reply=len(reply),model_request=len(frame(compact_req)),model_reply=len(frame(compact_out)))
                if j < 65:
                    for k,n in counts.items():
                        totals[k]+=n
                else:
                    correction=counts
            prior_request,prior_reply=req,out
        p.stdin.close()
        assert p.wait(timeout=20)==0
    print(json.dumps(dict(steady_64=totals,early_correction=correction),indent=2))

if __name__=="__main__":
    run(sys.argv[1])
