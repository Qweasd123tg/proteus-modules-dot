"""Read-only validation of archived Anchor evidence, never executes experimental code."""
from pathlib import Path
import csv
import hashlib
import json

root = Path(__file__).resolve().parent
sha = lambda data: hashlib.sha256(data).hexdigest()

m = root / "MANIFEST.sha256"
for line in m.read_text().splitlines():
    digest, name = line.split("  ", 1)
    assert sha((root / name).read_bytes()) == digest, name
o = json.loads((root / "ORIGINALS.json").read_bytes())
for row in o["files"]:
    data = (root / row["archived_path"]).read_bytes()
    assert len(data) == row["archived_bytes"] and sha(data) == row["archived_sha256"], row["path"]
    if row["mode"] == "exact":
        assert row["archived_sha256"] == row["original_sha256"]
        assert row["archived_bytes"] == row["original_bytes"]
    else:
        assert row["mode"] in ("path-normalized", "portable-recipe"), row

expected = {}
with (root / "timing.csv").open(newline="") as f:
    for row in csv.DictReader(f):
        path = "bench-%s-%s-%s.log" % (row["case"], row["pair"], row["label"])
        assert path not in expected
        expected[path] = row["raw_sha256"]
assert len(expected) == 351
for folder, count in [("actual-perf-scroll-ab", 27), ("actual-perf-scroll-repeat", 36)]:
    rows = json.loads((root / folder / "results.json").read_bytes())
    assert len(rows) == count
    for row in rows:
        assert row["perf"]["scenario"] == "scroll" and row["perf"]["units"] == 403
        path = folder + "/pair-%s-%s/run.log" % (row["pair"], row["label"])
        assert path not in expected
        expected[path] = row["raw_sha256"]
rows = json.loads((root / "actual-native-candidate/results.json").read_bytes())
assert len(rows) == 12 and all(row["passed"] and row["exit"] == 0 for row in rows)
for row in rows:
    path = "actual-native-candidate/" + row["selector"].replace("::", "--") + "/run.log"
    assert path not in expected
    expected[path] = row["raw_sha256"]
count = 0
for row in o["raw_log_packs"]:
    data = (root / row["archived_path"]).read_bytes()
    assert len(data) == row["archived_bytes"] and sha(data) == row["archived_sha256"]
    records = list(map(json.loads, data.splitlines()))
    assert len(records) == row["original_log_count"]
    assert sum(entry["bytes"] for entry in records) == row["original_log_bytes"]
    for entry in records:
        raw = entry["utf8"].encode("utf-8")
        assert len(raw) == entry["bytes"]
        assert sha(raw) == entry["sha256"] == expected.pop(entry["path"])
        count += 1
assert count == 426 and not expected
print(f"PASS: {count} exact raw logs, {len(o['files'])} stand-alone archived witnesses, all staged SHA-256 checks")
