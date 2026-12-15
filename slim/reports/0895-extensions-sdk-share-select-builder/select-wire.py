#!/usr/bin/env python3
"""Real compiled SDK worker, synthetic select data, no Core or network."""
import hashlib
import itertools
import json
import subprocess
import sys

def payload(value):
    return json.dumps(value, ensure_ascii=False, separators=(",",":")).encode()

scalars = [
    None, False, True, "", "🦀 \r\n\"\\\t\0", -9223372036854775808,
    18446744073709551615, 0, 1, 1., -0., 0., 1.25, -1.2e274, 4.9406564584124654e-324
]
values = scalars + [
    [], {}, [1, {"z": "é", "a": False}], {"z": 0, "a": 1}, {"a": 1, "z": 0},
    {"null": None, "x": [1, False]}, {"null": False, "x": [1, None]},
    {"same": ["λ"*1024, {"b": -0.0, "a": 0.0}], "rare": [["a"]]}
]
def choices(seq):
    return [{"value":value,"label":f"choice {i} ❄"} for i,value in enumerate(seq)]

cases = []
for variant, selected in itertools.product(
        ([], values, list(reversed(values)), values[3:9]*4, values*16), values+["missing"]):
    cases.append({"choices":choices(variant),"selected":selected,
                  "id":"choose-🧬","title":"Заголовок\t","action":"проверка"})
for selected in (True, False, None, 0.):
    cases.append({"choices":[{"label":"missing"},{"label":"same","value":selected},
                             {"label":"same","value":selected}],"selected":selected})
frames = [payload({"type":"hello","protocol":1,"features":[]})]
for i, case in enumerate(cases):
    context = "two" if i%2 else "one"
    frames.append(payload({"type":"render","surface":"page","view":f"view{i}",
                            "context":context, "session_dir":"/local-fixture",
                            "argument":payload(case).decode()}))
    frames.append(payload({"type":"close","view":f"view{i}"}))
result = subprocess.run([sys.argv[1]], input=b"\n".join(frames)+b"\n",
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25, check=True)
assert not result.stderr, result.stderr
replies = list(map(json.loads, result.stdout.splitlines()))
assert len(replies)==len(cases), (len(replies), len(cases))
def same(a,b):
    # Rust serde_json only distinguishes float vs int and string/bool types;
    # comparison of objects is independent of their insertion order.
    if type(a) != type(b):
        return False
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(same(v,b[k]) for k,v in a.items())
    if isinstance(a,list):
        return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b
rows=0
for i,(message,case) in enumerate(zip(replies,cases)):
    assert message["type"]=="view" and message["view"]==f"view{i}" and message["session_dir"]=="/local-fixture", (i,message)
    root=message["root"]
    assert list(root)==["type","id","label","action","options"], root
    assert root["type"]=="select" and root["id"]==case.get("id","") and root["label"]==case.get("title",""), (i,root)
    assert root["action"]==case.get("action",""), (i,root)
    assert len(root["options"])==len(case["choices"]), (i,root)
    for row,original in zip(root["options"],case["choices"]):
        assert list(row)==["label","value","selected"], row
        assert row["label"]==original.get("label","") and payload(row["value"])==payload(original.get("value")), row
        assert row["selected"]==same(original.get("value"),case["selected"]), (i,row,case["selected"])
        rows += 1
print(len(cases),len(frames),rows,len(result.stdout),hashlib.sha256(result.stdout).hexdigest())
