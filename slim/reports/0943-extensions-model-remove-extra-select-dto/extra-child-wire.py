#!/usr/bin/env python3
"""Actual Model worker: extra selects are lazy, addressed and private to live summary."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

pkg = Path(sys.argv[1]).resolve()
manifest = json.loads((pkg / "extension.json").read_text())
ID = "org.example/стиль:β"
ACTION = "setting:" + ID


def control(id, label, current, options):
    return {"id": id, "name": label,
            "control": {"type": "select", "value": current, "options": options}}


def picked(root):
    return [node for node in root.get("children", []) if node.get("action") == ACTION]


def capture(grouped, layout, size, directory):
    first = {"edited": 1, "lang": "русский 🧪"}
    first_options = [
        {"name": "Compact", "value": first},
        *[{"name": f"Choice №{n}", "value": {"case": n}} for n in range(size)],
    ]
    second_options = [
        {"name": "Same · второй", "value": first},
        {"name": "Other", "value": 2}, {"name": "Unset"}, None,
    ]
    settings = [
        control("model", "Model", "a", [{"name": "Alpha", "value": "a"},
                                        {"name": "Beta", "value": "b"}]),
        control(ID, "Первый", first, first_options),
        {"id": ID, "name": "не select", "control": {"type": "range", "value": None}},
        control(ID, "Второй", 2, second_options),
    ]
    state = {"config": {"model": {"provider": "openai_codex", "name": "a"},
                        "model_options": [
                            {"provider": "openai_codex", "name": "a"},
                            {"provider": "openai_codex", "name": "b"},
                            {"provider": "ChatGPT", "name": "other"},
                        ],
                        "session_settings": settings}}
    ctx = {"context": "local", "session_dir": "/synthetic"}
    features = list(manifest["required_features"])
    if grouped:
        features.append("widgets.picker.v4")
    if layout:
        features.append("widgets.popup_layout.v1")
    data = [{"type": "hello", "protocol": 1, "features": features, "workspace": "/fixture"},
            {"type": "session_snapshot", **ctx, "state": state, "entries": []}]
    def render(view):
        data.append({"type": "render", **ctx, "surface": "popup", "view": view})
    def action(view, seq, key, value=None):
        data.append({"type": "action", "view": view, "sequence": seq,
                     "action": key, "value": value})
    def refuse(id):
        data.append({"type": "command_result", **ctx, "id": f"setting-{id}",
                     "error": "synthetic refusal"})
    render("left")
    action("left", 1, "models")
    render("right")
    action("left", 2, "back")
    action("right", 3, ACTION)
    action("left", 4, "model", {"provider": "openai_codex", "model": "b"} if grouped else "b")
    action("right", 5, ACTION, 2)
    refuse(2)
    refuse(1)
    data.append({"type": "close", "view": "left"})
    render("left")
    process = subprocess.run(
        manifest["command"], cwd=pkg,
        env=dict(os.environ, XDG_CONFIG_HOME=directory),
        input=b"".join((json.dumps(item, ensure_ascii=False)+"\n").encode() for item in data),
        timeout=10, check=True, capture_output=True,
    )
    assert not process.stderr, process.stderr
    frames = [json.loads(line) for line in process.stdout.splitlines()]
    writes = [f for f in frames if f["type"] == "set_session"]
    assert [(f["view"], f["setting"]) for f in writes] == [
        ("right", {"id": ID, "value": None}), ("left", {"id": "model", "value": "b"})
    ], writes
    assert all(f["session_dir"] == "/synthetic" and f["context"] == "local" for f in writes)
    roots = [f for f in frames if f["type"] == "view"]
    assert all(f["session_dir"] == "/synthetic" for f in roots)
    left, right = [[f for f in roots if f["view"] == view] for view in ["left", "right"]]
    assert picked(left[0]["root"]) == picked(right[0]["root"])
    assert picked(left[0]["root"]) == picked(left[-1]["root"])
    assert len(picked(left[0]["root"])) == 2
    child = [f for f in left if f["sequence"] == 1]
    assert child and all(not picked(f["root"]) and f["root"]["transition"] == "models" for f in child)
    if layout:
        assert child[0]["root"]["popup_layout"]["page"] == "child"
    # The write is blocked while the model is pending. Its refusal restores
    # the rows; the independent setting refusal then restores the old value.
    assert [bool(picked(f["root"])) for f in right if f["sequence"] == 5] == [False, True, True]
    pending = [p for f in right if f["sequence"] == 3 and (p := picked(f["root"]))]
    assert pending, right
    for rows in pending:
        assert [row["label"] for row in rows] == ["Первый", "Второй"]
        assert [len(row["options"]) for row in rows] == [size+1, 4]
        assert not any(option["selected"] for option in rows[0]["options"])
        assert [option["selected"] for option in rows[1]["options"]] == [False, False, True, True]
    restored = picked(right[-1]["root"])
    assert restored == picked(right[0]["root"])
    assert [option["selected"] for option in restored[1]["options"]] == [True, False, False, False]
    return len(frames), len(writes), process.stdout


digest = hashlib.sha256()
frames = writes = nbytes = 0
with tempfile.TemporaryDirectory(prefix="model-extra-") as temp:
    for grouped, layout, size in itertools.product([False, True], [False, True], [0, 20, 256]):
        new_frames, new_writes, raw = capture(grouped, layout, size, temp)
        digest.update(raw)
        frames += new_frames
        writes += new_writes
        nbytes += len(raw)
print(12, frames, writes, nbytes, digest.hexdigest())
