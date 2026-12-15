"""Single-line label experiment: whole document vs composed content."""
import json
import re
import subprocess
import sys

hello = {"type":"hello","protocol":1,"workspace":"/fixture",
         "features":["surfaces.content.v1","widgets.rich_text.v1","widgets.rich_text.inlines.v1",
                     "widgets.content.v1","widgets.code_embedded.v1"]}
def encode(x):
    return (json.dumps(x,separators=(",",":"))+"\n").encode()

def worker(exe, cases):
    feed=bytearray(encode(hello))
    for index,item in enumerate(cases,1):
        for view in ("warm","fresh"):
            base={"context":view,"view":view,"session_dir":"/"+view}
            payload={"language":"text/markdown","source":item["source"],
                     "source_revision":index,"context":{"languages":[]}}
            feed += encode(dict(base,type="render",surface="content",content=payload))
            if view=="fresh":
                feed += encode(dict(base,type="close"))
    done = subprocess.run([exe], input=feed, capture_output=True, timeout=45, check=True)
    assert not done.stderr, done.stderr[:400]
    out = [json.loads(s) for s in done.stdout.splitlines()]
    assert len(out)==2*len(cases), len(out)
    for i,(warm,cold) in enumerate(zip(out[::2],out[1::2]),1):
        assert warm["view"]=="warm" and cold["view"]=="fresh"
        assert warm["source_revision"]==cold["source_revision"]==i
        assert warm["root"]==cold["root"], (i,cases[i-1]["case"])
    return [dict(row["root"]) for row in out[::2]]

def links(node):
    if isinstance(node,dict):
        for k,v in node.items():
            if k == "html":
                for href, text in re.findall(r'<a href="(https://example\.org/[^"]+)"[^>]*>(REF_[ABCD])</a>', v):
                    yield [text,href]
            elif isinstance(v,(list,dict)):
                yield from links(v)
    elif isinstance(node,list):
        for child in node:
            yield from links(child)

oracle, before, after = sys.argv[1:]
cases=[json.loads(s) for s in subprocess.check_output([oracle]).splitlines()]
pre=worker(before,cases)
post=worker(after,cases)
broken = []
before_fail = after_fail = changes = 0
scope = ["negative","multiline"]
for index,(case,a,b) in enumerate(zip(cases,pre,post)):
    expected = case["links"]
    actual_a, actual_b = list(links(a)), list(links(b))
    assert case["case"] not in scope or a == b, (case["case"],repr(case["source"][:100]))
    if case["case"] in scope:
        continue
    if actual_a != expected: before_fail += 1
    if actual_b != expected:
        after_fail += 1
        if len(broken) < 15: broken.append((case["case"],expected,actual_a,actual_b,repr(case["source"][:170])))
    changes += a != b
for issue in broken:
    print(issue)
print("cases",len(cases),"baseline misses",before_fail,"candidate misses",after_fail,"changed",changes)

assert (len(cases), before_fail, after_fail, changes) == (2_093, 1_548, 0, 1_548)
