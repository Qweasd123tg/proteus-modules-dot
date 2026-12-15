"""Compare view-local default-effort lifetimes through the real stdio worker.

No real Core, sessions, providers or network endpoints.
The preview fence runs in its own context solely to delimit stdout reliably.
"""
import argparse
import hashlib
import json
import queue
import subprocess
import threading
from collections import Counter
from pathlib import Path

FEATURES = [
    "session.settings.v1", "widgets.picker.v3", "widgets.transitions.v1",
    "surfaces.preview.v1", "session.state_only.v1",
    "widgets.badge_preview.v1", "widgets.steps.state.v1",
    "widgets.popup_layout.v1",
]
GROUPED = "widgets.picker.v4"
P, Q = "fixture-one", "fixture-two"
A, B, C = ("a", "/fixture/main"), ("b", "/fixture/main"), ("c", "/fixture/other")
NA = object()


def raw(message):
    return json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def hello(features):
    return dict(type="hello", protocol=1, features=features, workspace="/fixture")


def context(where):
    return dict(type="context", context=where[0], session_dir=where[1], workspace="/fixture")


def config(provider=P, model="common", value="_default", *, available=True, manual_default=False):
    rows = [
        {"id": "model", "control": {"type": "select", "value": model, "options": [
            {"value": model, "name": model}, {"value": "spare", "name": "Другая"}]}},
        {"id": "reasoning_effort", "control": {"type": "select", "options": [
            {"value": "_default", "name": "Авто"},
            {"value": "effort:low", "name": "Низкое"},
            {"value": "effort:high", "name": "Высокое"},
        ]}},
        {"id": "flavor", "name": "Стиль", "control": {"type": "select", "value": "one",
         "options": [{"value": "one", "name": "one"}, {"value": "two", "name": "two"}]}},
    ]
    if value is not NA:
        rows[1]["control"]["value"] = value
    if not available:
        del rows[1]
    catalog = [{"provider": provider, "name": model, "reasoning_efforts": ["low", "high"]}]
    if manual_default:
        catalog[0]["default_reasoning_effort"] = "high"
    return {"profile": "синтетический", "model": {"provider": provider, "name": model},
            "model_options": catalog, "session_settings": rows}


def snapshot(where, cfg=None, *, activity="idle", connected=True):
    return dict(type="session_snapshot", context=where[0], session_dir=where[1], entries=[],
                state={"connected": connected, "activity": {"status": activity},
                       "config": config() if cfg is None else cfg})


def render(where, view, surface):
    return dict(type="render", context=where[0], session_dir=where[1], view=view, surface=surface)


def action(view, name, value=None, seq=1):
    return dict(type="action", view=view, action=name, value=value, sequence=seq)


def close(view):
    return dict(type="close", view=view)


def history(frames):
    return [frame for frame in frames if frame["type"] == "set_session"]


def last(frames, view, kind="view"):
    return next(frame for frame in reversed(frames) if frame["type"] == kind and frame["view"] == view)


def nav(frames, view, location, seq=None):
    frame = last(frames, view)
    root = frame["root"]
    if root.get("gap") == "medium":
        root = root["children"][-1]
    assert root["transition"] == location, (view, location, frame)
    if seq is not None:
        assert frame["sequence"] == seq, (view, seq, frame)


def expect_defaults(frames, *commands):
    observed = []
    for frame in history(frames):
        entry = frame["setting"]
        value = entry["value"]
        assert entry["id"] == "reasoning_effort" and value["if_unset"] == "effort:low", entry
        observed.append((frame["view"], frame["context"], frame["session_dir"],
                         value["model"]["provider"], value["model"]["model"]))
    expected = [(view, *where, prov, name) for view, where, prov, name in commands]
    assert observed == expected, (observed, expected, frames)


def acknowledgement(frames, view, cfg=None, *, rejected=True):
    [cmd] = [x for x in history(frames) if x["view"] == view]
    return dict(type="command_result", context=cmd["context"], session_dir=cmd["session_dir"],
                id=cmd["id"], config=cfg, error="Учебный отказ" if rejected else None)


class Worker:
    def __init__(self, binary, features):
        self.child = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE)
        self.queue = queue.Queue()
        self.reader = threading.Thread(target=self.read)
        self.reader.start()
        self.marks = Counter()
        self.trace = bytearray()
        self.fence = ("wire-fence", None)
        self.send(hello(features), context(self.fence))

    def read(self):
        for line in self.child.stdout:
            self.queue.put(line)
        self.queue.put(None)

    def send(self, *messages):
        self.child.stdin.write(b"".join(raw(msg) for msg in messages))
        self.child.stdin.flush()

    def step(self, label, *messages):
        self.phase = label
        self.send(*messages, render(self.fence, "wire-fence-view", "preview"))
        items = []
        self.trace.extend(raw({"fixture_phase": label}))
        while True:
            line = self.queue.get(timeout=6)
            assert line is not None, (self.child.returncode, self.child.stderr.read())
            frame = json.loads(line)
            if frame.get("view") == "wire-fence-view":
                break
            self.trace.extend(line)
            self.marks[frame["type"]] += 1
            items.append(frame)
        self.send(close("wire-fence-view"))
        return items

    def finish(self):
        self.child.stdin.close()
        if self.child.poll() is None:
            try:
                self.child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
        self.reader.join(timeout=5)
        error = self.child.stderr.read()
        assert (self.child.returncode, error) == (0, b""), error


def workflow(binary, grouped):
    features = FEATURES + ([GROUPED] if grouped else [])
    w = Worker(binary, features)
    try:
        # Missing admission, input control or activity should not acquire a view lease.
        w.step("setup", context(A), context(B), context(C), snapshot(C))
        for label, snap in [
            ("disconnected", snapshot(A, connected=False)),
            ("running", snapshot(A, activity="running")),
            ("provider-default", snapshot(A, config(manual_default=True))),
            ("missing-control", snapshot(A, config(available=False))),
        ]:
            frames = w.step(label, snap, render(A, "target", "badge"))
            expect_defaults(frames)
        frames = w.step("admit", snapshot(A))
        expect_defaults(frames, ("target", A, P, "common"))
        reject = acknowledgement(frames, "target")
        expect_defaults(w.step("reject-once", reject, render(A, "target", "badge")))

        # Acquiring and clearing a navigation state cannot retire the old default
        # attempt. A sibling in this same session keeps its own navigation.
        frames = w.step("siblings-and-demo", render(A, "target", "popup"),
                        action("target", "models", seq=11), render(B, "sibling", "popup"),
                        action("sibling", "models", seq=21), render(A, "target", "preview"))
        expect_defaults(frames)
        nav(frames, "target", "summary", 11)
        nav(frames, "sibling", "models", 21)
        frames = w.step("demo-only-actions", action("target", "models", seq=12),
                        action("target", "escape", seq=13),
                        action("target", "model", "Модель B", seq=14),
                        action("target", "effort", None, seq=15))
        expect_defaults(frames)
        assert "Модель B" in str(last(frames, "target")), frames
        nav(frames, "target", "summary", 15)
        nav(frames, "sibling", "models", 21)
        frames = w.step("recreate-live-home", render(A, "target", "popup"))
        expect_defaults(frames)
        nav(frames, "target", "summary", 15)
        frames = w.step("open-live-child", action("target", "models", seq=16))
        expect_defaults(frames)
        nav(frames, "target", "models", 16)

        frames = w.step("reset-child-without-closing", render(A, "target", "page"),
                        render(A, "target", "popup"), render(A, "target", "badge"),
                        action("target", "models", seq=17))
        expect_defaults(frames)
        nav(frames, "target", "summary", 16)   # before the badge rebind
        nav(frames, "sibling", "models", 21)
        assert not any(x["type"] == "close_popup" for x in frames)

        # Null/missing or invalid controls do not justify a new automatic write.
        for pos, cfg in enumerate((config(value=None), config(value=NA), config(available=False),
                                   config(value={"malformed": True}))):
            frames = w.step(f"input-absence-{pos}", snapshot(A, cfg), snapshot(A))
            expect_defaults(frames)

        # The same-session window move owns the same view; real close does not.
        frames = w.step("same-window-move", dict(type="rehost", context=B[0], view="target"))
        expect_defaults(frames)
        frames = w.step("second-badge", render(B, "other-badge", "badge"))
        expect_defaults(frames, ("other-badge", B, P, "common"))
        reject = acknowledgement(frames, "other-badge")
        expect_defaults(w.step("reject-second-view", reject))
        frames = w.step("same-view-close-reopen", close("target"), render(B, "target", "badge"))
        expect_defaults(frames, ("target", B, P, "common"))
        reject = acknowledgement(frames, "target")
        expect_defaults(w.step("retire-second-attempt", reject))

        # Write observation is rearmed only on confirmed explicit value, not on
        # readonly/default or a refusal. Changing the catalog route also re-arms.
        expect_defaults(w.step("readonly-default", hello([f for f in features
                        if f != "session.settings.v1"]), snapshot(A), hello(features), snapshot(A)))
        expect_defaults(w.step("readonly-explicit-retires", hello([f for f in features
                        if f != "session.settings.v1"]), snapshot(A, config(value="effort:high")),
                        snapshot(A)))
        frames = w.step("writable-again", hello(features), render(B, "target", "badge"))
        expect_defaults(frames, ("target", B, P, "common"))
        acknowledged = acknowledgement(frames, "target", config(value="effort:low"), rejected=False)
        expect_defaults(w.step("acknowledged-explicit", acknowledged))
        frames = w.step("explicit-reset", snapshot(A))
        # The first rendered badge in its preserved order gets the next command.
        [first] = history(frames)
        expect_defaults(frames, (first["view"], B, P, "common"))
        # Replace the configuration while a write is pending. Keep the old
        # failed attempt isolated to its route; do not leak the pending choice.
        expect_defaults(w.step("same-name-new-provider-pending", snapshot(A, config(provider=Q))))
        frames = w.step("same-name-new-provider-rejected", acknowledgement(frames, first["view"]))
        [new] = history(frames)
        expect_defaults(frames, (new["view"], B, Q, "common"))
        frames = w.step("other-window-tries-its-new-provider",
                        acknowledgement(frames, new["view"]))
        other = ({"target", "other-badge"} - {new["view"]}).pop()
        expect_defaults(frames, (other, B, Q, "common"))
        expect_defaults(w.step("same-name-new-provider-throttled",
                               acknowledgement(frames, other), close("other-badge")))
        # Moving to a different session clears only the departing subject;
        # rehosting siblings in the original chat does not duplicate it.
        frames = w.step("move-between-sessions", dict(type="rehost", context=C[0], view="target"))
        expect_defaults(frames, ("target", C, P, "common"))
        expect_defaults(w.step("reject-other-session", acknowledgement(frames, "target")))
        frames = w.step("back-to-original-session", dict(type="rehost", context=A[0], view="target"))
        expect_defaults(frames, ("target", A, Q, "common"))
        assert not any(x["type"] == "set_session" for x in w.step(
            "replay-read-only-demo", render(A, "target", "preview"),
            action("target", "setting:flavor", "two", seq=31),
            action("target", "model", "Модель B", seq=32)))
    except AssertionError as error:
        raise AssertionError(f"fixture phase {w.phase}") from error
    finally:
        w.finish()
    return w.trace, w.marks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("binary", type=lambda path: Path(path).resolve())
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    data = bytearray()
    for group in (False, True):
        trace, marks = workflow(args.binary, group)
        data.extend(raw({"grouped": group}))
        data.extend(trace)
        print(f"grouped={group} responses={sum(marks.values())} {dict(sorted(marks.items()))} "
              f"size={len(trace)} sha256={hashlib.sha256(trace).hexdigest()}")
    args.output.write_bytes(data)


if __name__ == "__main__":
    main()
