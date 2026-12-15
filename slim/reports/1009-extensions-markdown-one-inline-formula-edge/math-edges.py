#!/usr/bin/env python3
"""Compare native Markdown JSON-lines across literal and parser math paths."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

binary = Path(sys.argv[1]).resolve()
features = [
    "widgets.rich_text.inlines.v1", "surfaces.content.v1", "widgets.rich_text.v1",
    "widgets.content.v1", "widgets.code_embedded.v1", "surfaces.preview.v1",
]
messages = [{"type": "hello", "protocol": 1, "features": features}]
checks = []

def case(view, revision, text, expected=None, *, languages=("latex",), plain=False):
    messages.append({
        "type": "render", "context": "formula-fixture", "session_dir": "/fixture",
        "surface": "content", "view": view,
        "content": {"source": text, "source_revision": revision,
                    "language": "text/plain" if plain else "text/markdown",
                    "context": {"languages": languages}},
    })
    checks.append((view, revision, expected, plain, ("latex" if "latex" in languages else "tex") if languages else None))

edges = ["", " ", "\u00a0", "\u2003", "\u200b", "\t", "\r", "\n", "\r\n", "$", "\\", "🧪"]
for i, (left, right) in enumerate(product(edges, repeat=2)):
    view = f"edge-{i}"
    form = f"${left}α{right}$"
    for rev, src in enumerate([form, f"Цена $100 then {form} здесь", f"`{form}` · $x+y$", form], 1):
        case(view, rev, src, ["x+y"] if rev == 3 and "\n" not in form and "\r" not in form else None)
    messages.append({"type": "close", "view": view, "context":"formula-fixture","session_dir":"/fixture"})

cases = [
    ("$α$", ["α"]),
    ("Price $100 and **$x$** and $y$.", ["x", "y"]),
    ("$ α $", []),
    ("$\u00a0α$", []),
    ("$α\u2003$", []),
    ("$α$7", []),
    ("$$", []),
    ("$​α$!", ["\u200bα"]),
    ("$α$.", ["α"]),
    ("$α\r\nβ$", []),
    ("[safe $x$](https://example.invalid/a)", ["x"]),
    ("![alt $x$](https://example.invalid/a)", []),
    ("Paragraph [^a]\n\n[^a]: footnote $x$\n", ["x"]),
    ("**$Ж$**", ["Ж"]),
    ("\u00a0$ж$\u00a0", ["ж"]),
]
for i, (src, expected) in enumerate(cases):
    view = f"known-{i}"
    case(view, 1, src, expected, languages=("tex",))
    case(view, 2, src, expected, languages=("tex", "latex"))
    case(view, 3, src, [], languages=())
    case(view, 4, src, [], plain=True)

# Count bytes, not Unicode scalar values, in the parser's 32 KiB cap.
for i, n in enumerate([32767, 32768, 32769]):
    body = "я" * (n // 2) + "z" * (n % 2)
    assert len(body.encode()) == n
    expected = [body] if n <= 32768 else []
    case(f"bound-{i}", 1, f"${body}$", expected)
    case(f"bound-{i}", 2, f"Here is ${body}$. ", expected)
    case(f"bound-{i}", 3, f"${body}$ потом **$z$**", [*expected,"z"])
    messages.append({"type": "close", "view": f"bound-{i}", "context":"formula-fixture","session_dir":"/fixture"})

def encode(value):
    return json.dumps(value, ensure_ascii=False,separators=(",", ":")).encode()

def nodes(value):
    yield value
    for child in value.get("children", []):
        yield from nodes(child)

raw=b"".join(encode(msg)+b"\n" for msg in messages)
result=subprocess.run([binary],input=raw,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
assert not result.stderr, result.stderr
frames=result.stdout.splitlines()
assert len(frames)==len(checks), (len(frames),len(checks))
verified=inlines=0
for raw, (view, rev, expected, plain, language) in zip(frames, checks):
    f=json.loads(raw)
    assert (f["type"],f["view"],f["source_revision"])==("view",view,rev), (view,rev,f)
    slots=[s for widget in nodes(f["root"]) for s in widget.get("inlines",[])]
    if expected is not None:
        actual=[s["source"] for s in slots]
        assert actual==expected, (view,rev,[s[:40] for s in actual],[s[:40] for s in expected])
        verified+=1
    if plain:
        assert not slots
    assert all(s["language"] == language for s in slots)
    inlines+=len(slots)
print(len(checks),verified,inlines,len(result.stdout),sha256(result.stdout).hexdigest())
