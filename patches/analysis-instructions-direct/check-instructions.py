"""Compare rendered instruction details from two packaged Analysis workers."""
import hashlib
import json
from pathlib import Path
import sys

checkout, before, after = map(Path, sys.argv[1:])
sys.path.insert(0, str(checkout.resolve() / "tests"))
import wire

baseline = wire.analysis
blocks = [{"kind": "system", "priority": 0, "text": f"  Ж🧩 {i:04d}\r\n" + "data " * 60}
          for i in range(1024)]
blocks += [{"kind": {"developer": {}}, "priority": False, "text": {"b": [True, None], "a": 1}}]
blocks += [{"kind": {"developer": {}}, "priority": False}]
def fixture():
    report = baseline()
    report["selected"]["steps"][0]["data"]["request"]["instructions"] = blocks
    return report
wire.analysis = fixture
action = wire.Process.action

def select_model(process, view, name, value, sequence=1):
    return action(process, view, name, 1 if name == "step" else value, sequence)

wire.Process.action = select_model

def frames(package):
    return wire.exercise(package.resolve())

old, new = frames(before), frames(after)
assert old == new, "Analysis wire mismatch"
expected = "\n\n".join(
    [f"[system · приоритет 0]\n{b['text']}" for b in blocks[:-2]] +
    ['[developer · приоритет False]\n{"b": [true, null], "a": 1}', '[developer · приоритет False]\n']
)
matched = [n for m in new if m.get("type") == "view"
           for n in wire.walk(m["root"]) if n.get("type") == "code" and n.get("text") == expected]
assert matched, "fixture did not visit the altered model details"
assert all(n["height"] == 360 for n in matched)
encoded = json.dumps(new, ensure_ascii=False).encode()
print(json.dumps({"blocks": len(blocks), "matching_decoded_frames": len(new),
                  "body_bytes": len(expected.encode()), "sha256": hashlib.sha256(encoded).hexdigest()}))
