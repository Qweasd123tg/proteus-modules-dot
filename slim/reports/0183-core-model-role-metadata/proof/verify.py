"""Compare native loader traces, then verify nonserialized role data and specific outcomes."""
import collections
import hashlib
import json
from pathlib import Path


def digest(b):
    return hashlib.sha256(b).hexdigest()


root = Path.cwd().resolve()
lab = root / "lab"
inputs = (lab / "cases.jsonl").read_bytes()
left = (lab / "base.trace").read_bytes()
right = (lab / "src.trace").read_bytes()
assert left == right, "loader outputs differ; inspect the first mismatching record locally"
rows = list(map(json.loads, left.splitlines()))
cases = list(map(json.loads, inputs.splitlines()))
assert [r["case"] for r in rows] == [r["case"] for r in cases]
by_name = {r["case"]: r for r in rows}
assert len(by_name) == len(cases) == 521
summary = {
    "inputs_sha256": digest(inputs.replace(bytes(root), b"<ROOT>")),
    "trace_sha256": digest(left.replace(bytes(root), b"<ROOT>")),
    "input_manifest_sha256": digest((lab / "inputs.sha256").read_bytes()),
    "load": sum(not ("edit" in c or "modes" in c) for c in cases),
    "load_with_settings_edits": sum("edit" in c or "modes" in c for c in cases),
    "rows": len(rows),
}
for filetype in ("json", "toml", "stock"):
    group = [r for r in rows if r["case"].startswith(filetype + "/")]
    summary[filetype] = {
        "accepted": sum("error" not in v for v in group),
        "rejected": sum("error" in v for v in group),
    }
for case in rows:
    if "error" not in case:
        assert "unserialized_model" in case and "unserialized_behavior" in case
        assert "direct_roles" in case and "has_choice_metadata" in case
for ext in ("json/", "toml/"):
    def case(suffix):
        return by_name[ext + suffix]

    assert [role[:4] for role in case("root")["direct_roles"]] == [
        ["inherit", None, True, False], ["inline", "cheap", True, True],
        ["outer", "equal", True, False], ["legacy", "cheap", True, True],
        ["external", "main", False, False], ["owned", "local", False, True],
        ["shadow", "main", False, False], ["empty", None, False, False],
        ["old-empty", None, False, False], ["old-owned", "local", False, True],
        ["complex", None, False, False], ["workflow", None, True, False],
        ["workflow-fixed", "equal", True, True], ["reader/~", None, True, False],
    ]
    assert case("root")["catalogue_writable"] is True
    assert case("child/owned")["catalogue_writable"] is False
    assert case("child/old-owned")["catalogue_writable"] is True
    assert case("child/complex")["choice_writable"] is False
    assert case("selector/0")["saved_choice"] == "модель/~1"
    assert case("directory")["catalogue_writable"] is False
    assert case("include/3/read")["catalogue_writable"] is False
    assert all(not role[2] for role in case("include/3/read")["direct_roles"])
    assert len(case("large/aliases")["direct_roles"]) == 24
    assert "error" in case("role-edit/workflow/0")
for stem, nroles in [("opencode-go", 0), ("codex-go", 2)]:
    row = by_name["stock/" + stem + ".config.toml"]
    assert len(row["effective"]["providers"]) == 29 and len(row["direct_roles"]) == nroles
assert summary["json"] == {"accepted": 124, "rejected": 136}
assert summary["toml"] == {"accepted": 120, "rejected": 128}
assert summary["stock"] == {"accepted": 13, "rejected": 0}
print(json.dumps(summary, indent=2, sort_keys=True))
