"""Condense two file-only traces after the guard and wire checks."""
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
import matrix as m
import wire as w

if not __debug__ or len(sys.argv) != 3:
    raise SystemExit("summary.py OLD/observations.jsonl NEW/observations.jsonl")

def sha(text):
    return sha256(text.encode("utf-8")).hexdigest()

cases = list(m.examples())
old, new = [w.observations(name, cases) for name in sys.argv[1:]]
rows = ["case\texpected\told_disk\told_read\tnew_disk\tnew_read\tpair\told_sha256\tnew_sha256"]
fixed = Counter()
controls = Counter()
for c in cases:
    left, right = old[c.name], new[c.name]
    w.check(c, left, right)
    (a, ar), (b, br) = left[0], right[0]
    shape, depth, op = c.name.split("/")
    raw_a = c.load(a)["tools"].get("mcp_servers")
    raw_b = c.load(b)["tools"].get("mcp_servers")
    if left == right:
        controls[shape] += 1
        status = "identical-both-passes"
    else:
        assert raw_a is None and not ar and br and raw_b
        assert not left[1][1] and right[1][1] == br
        fixed[shape] += 1
        status = "restored"
    values = (c.name, len(c.expected), "absent" if raw_a is None else len(raw_a), len(ar),
              len(raw_b), len(br), status, sha(a), sha(b))
    rows.append("\t".join(map(str, values)))
    if c.name == "compact/0/unchanged":
        for title, text in (("input", c.text), ("old", a), ("new", b)):
            Path(f"example-{title}.toml").write_text(text)
    if c.name == "missing/0/fill":
        for n, (text, _) in enumerate(left, start=1):
            Path(f"existing-order-pass{n}.toml").write_text(text)
assert sum(fixed.values()) == 24 and sum(controls.values()) == 72
Path("cases.tsv").write_text("\n".join(rows) + "\n")
print(json.dumps({"pairs": len(cases), "saves_per_side_per_case": 2, "restored": fixed,
                  "unchanged_both_passes": controls}, sort_keys=True, indent=2))
