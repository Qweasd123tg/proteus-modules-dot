"""Run the real Plan binary in Current mode. Raw protocol on stdout; assertions required."""
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__:
    raise SystemExit("Run without -O")

pkg = Path(sys.argv[1]).resolve()
spec = json.loads((pkg / "extension.json").read_text())
user = {"role": "user", "tool": None}
a = {"context": "left", "session_dir": "/chat/a"}
sibling = {**a, "context": "sibling"}
b = {"context": "right", "session_dir": "/chat/b"}

def state(active):
    return {"execution": {"active": {} if active else None}}

def entry(rows, style, phase="done"):
    args = {"plan": [{"step": name, "status": status} for name, status in rows]}
    tool = {"name": "update_plan", "status": phase}
    if style == "effective":
        tool["args"] = {"plan": [{"step": "shadowed", "status": "pending"}]}
        tool["effective_args"] = args
    else:
        tool["args"] = json.dumps(args) if style == "encoded" else args
    return {"role": "assistant", "tool": tool}

def run(style, live, popup_first, reverse, ending, folder):
    base = [("saved", "pending")]
    draft = [("editing", "completed"), ("part 2", "in_progress")]
    other = [("other", "completed"), ("B", "completed"), ("separate", "pending")]
    done = [("finished", "completed")]
    frames = [{"type": "hello", "protocol": 1, "features": spec["required_features"],
               "workspace": "/work"}]
    expected, owners = [], {}

    def snapshot(ctx, rows, active):
        frames.append({"type": "session_snapshot", **ctx, "state": state(active), "entries": rows})

    def visible(view, projected):
        ctx, surface = owners[view]
        expected.append((view, ctx["session_dir"], surface, projected))

    def show(ctx, view, surface, projected):
        owners[view] = ctx, surface
        frames.append({"type": "render", **ctx, "view": view, "surface": surface})
        visible(view, projected)

    def update(ctx, projected, **change):
        frames.append({"type": "session_update", **ctx, "update": change})
        for view, (owner, _) in sorted(owners.items()):
            if owner["session_dir"] == ctx["session_dir"]:
                visible(view, projected)

    def close(view):
        del owners[view]
        frames.append({"type": "close", "view": view})

    for ctx in (a, sibling, b):
        frames.append({"type": "context", **ctx, "workspace": "/work",
                       "window_visual": {"revision": 1, "preferences": {}}})
    snapshot(a, [user, entry(base, style), entry(draft, style, "running")], live)
    snapshot(b, [user, entry(other, style)], False)
    first = draft if live else base
    order = ["popup", "badge"] if popup_first else ["badge", "popup"]
    show(a, "0", order[0], first)
    show(b, "other", "popup", other)
    show(sibling, "1", order[1], first)
    show(a, "2", "popup", first)
    for active in (not live, live, False):
        update(a, draft if active else base, type="state", state=state(active))
    update(b, other, type="state", state=state(True))
    update(a, [], type="entries", start=2, removed=1, entries=[entry(done, style)])
    update(sibling, done, type="state", state=state(True))
    update(a, done, type="entries", start=3, removed=0, entries=[])
    update(a, [], type="entries", start=3, removed=0, entries=[user])
    update(a, base, type="entries", start=4, removed=0, entries=[entry(base, style)])
    update(a, other, type="entries", start=4, removed=1, entries=[entry(other, style)])
    # Replacing the same tail with a rejected update cannot revive the previous turn.
    last = entry(draft, style, ending)
    final = draft if ending in ("running", "done") else []
    update(a, final, type="entries", start=4, removed=1, entries=[last])
    update(a, draft if ending == "done" else [], type="state", state=state(False))
    # Close siblings in opposite orders and reuse the ID in a different session.
    closing = ["0", "1"] if reverse else ["1", "0"]
    close(closing[0])
    snapshot(a, [user, entry(base, style)], False)
    for v in sorted([closing[1], "2"]):
        visible(v, base)
    show(b, closing[0], "badge", other)
    close(closing[1])
    update(sibling, [], type="entries", start=0, removed=2, entries=[])
    close("2")
    show(a, "2", "popup", [])
    update(b, base, type="entries", start=1, removed=1, entries=[entry(base, style)])
    show(a, "2", "badge", [])
    update(a, draft, type="entries", start=0, removed=0, entries=[entry(draft, style)])
    update(b, base, type="state", state=state(False))
    for view in list(owners):
        close(view)
    p = subprocess.run(spec["command"], cwd=pkg, env=dict(os.environ, XDG_CONFIG_HOME=folder),
                       input=b"".join((json.dumps(m) + "\n").encode() for m in frames),
                       capture_output=True, check=True, timeout=8)
    assert not p.stderr, p.stderr
    got = [json.loads(line) for line in p.stdout.splitlines()]
    assert len(got) == len(expected), (len(got), len(expected))
    for index, (response, (view, session, surface, rows)) in enumerate(zip(got, expected)):
        assert (response["view"], response["session_dir"]) == (view, session), (index, response, view, session)
        if surface == "badge":
            assert response["type"] == "badge" and response["hidden"] == (not rows), (index, response, rows)
            count = sum(status == "completed" for _, status in rows)
            title = f"План {count}/{len(rows)}" if rows else "План"
            assert response["title"] == title, (index, response, rows)
        else:
            assert response["type"] == "view"
            got_text = [x["children"][1]["text"] for x in response["root"]["children"]]
            assert got_text == [s for s, _ in rows], (index, response, rows)
    sys.stdout.buffer.write(p.stdout)
    return len(got)

with tempfile.TemporaryDirectory() as folder:
    counts = [run(*args, folder) for args in itertools.product(
        ("typed", "encoded", "effective"), (False, True), (False, True), (False, True),
        ("done", "running", "denied", "interrupted", "failed", "unknown"))]
print(f"processes={len(counts)} frames={sum(counts)}", file=sys.stderr)
