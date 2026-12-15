#!/usr/bin/env python3
"""Synthetic real stdio SDK peers. Expected product frame shapes, order and request identities."""
import hashlib
import itertools
import json
import subprocess
import sys

FEATURE = "surfaces.content.render_ack.v1"
hello = {"type": "hello", "protocol": 1, "workspace": "/empty",
         "features": [FEATURE], "server": {"origin": "", "token": ""}}
upgrade = {"type": "enable_content_render_ack", "nonce": "fifo-fixture"}

def render(source, rid=None, revision=7, view="content:fixture"):
    frame = {"type": "render", "context": "fixture", "surface": "content",
             "view": view, "session_dir": "/synthetic-session",
             "content": {"language": "markdown", "source": source,
                         "source_revision": revision}}
    if rid is not None:
        frame["render_request_id"] = rid
    return frame

def run(binary, frames, status=0):
    wire = b"".join((json.dumps(x, ensure_ascii=False) + "\n").encode() for x in frames)
    result = subprocess.run([binary], input=wire, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=10)
    assert result.returncode == status, result.stderr.decode()
    output = [json.loads(line) for line in result.stdout.splitlines()]
    return result.stdout, output

def requested(frames, rid, revision, kinds, expected):
    assert [f["type"] for f in frames] == kinds + ["render_done"], (rid, frames)
    end = frames[-1]
    assert end["outcome"] == expected and end["render_request_id"] == rid
    assert end["view"] == "content:fixture" and end["session_dir"] == "/synthetic-session"
    for f in frames[:-1]:
        assert f["view"] == "content:fixture"
        assert f["content_render"] == {"request_id": rid}
        if "source_revision" in f:
            assert f["source_revision"] == revision, f

def compare_peer(binary, nohttp):
    corpus = [
        ("none", ["content_error"], "declined"),
        ("one", ["view"], "complete"),
        ("many", ["view", "view"], "complete"),
        ("raw", ["view"], "complete"),
        ("raw-error", ["content_error"], "error"),
        ("error", ["view", "content_error"], "error"),
        ("panic", ["view", "content_error"], "error"),
        ("mixed-handler", ["content_error", "view", "content_error"], "error"),
    ]
    for n in range(1, 7):
        for sequence in map("".join, itertools.product("set", repeat=n)):
            corpus.append((sequence,
                           ["content_error" if k == "e" else "view" for k in sequence],
                           "error" if "e" in sequence else "complete"))
    cases = [(f"step-{i}", source, 1 + i, kinds, expected)
             for i, (source, kinds, expected) in enumerate(corpus)]
    frames = [hello, render("many"), upgrade]
    frames.extend(render(source, rid, revision) for rid, source, revision, _, _ in cases)
    error = render("one", "validation-error", 71)
    error["content"]["source"] = None
    frames.append(error)
    frames.append({"type": "rehost", "view": "content:fixture", "context": "fixture"})
    frames.extend([render("one", "after-rehost"),
                   {"type": "close", "view": "content:fixture"},
                   render("one", "after-close"),
                   render("one", "mount-other", view="content:other"),
                   render("foreign", "unrelated-output")])
    raw, output = run(binary, frames)
    assert [f["type"] for f in output[:4]] == [
        "capabilities", "view", "view", "content_render_ack_ready"]
    assert all("content_render" not in f for f in output[1:3])
    at = 4
    for rid, _, revision, kinds, expected in cases:
        end = at + len(kinds) + 1
        requested(output[at:end], rid, revision, kinds, expected)
        at = end
    requested(output[at:at+2], "validation-error", 71, ["content_error"], "error")
    at += 2
    # The malformed replacement does not clear the six roots of the prior
    # mounted source; rehost redraws that source with no request attached.
    unsolicited = output[at:at+6]
    assert len(unsolicited) == 6
    assert all(f["type"] == "view" and f["view"] == "content:fixture"
               and f["content_render"] == {"request_id": None} for f in unsolicited)
    at += 6
    for rid in ["after-rehost", "after-close"]:
        requested(output[at:at+2], rid, 7, ["view"], "complete")
        at += 2
    assert output[at]["content_render"] == {"request_id": "mount-other"}
    assert output[at+1]["render_request_id"] == "mount-other"
    assert output[at+2]["view"] == "content:other"
    assert output[at+2]["content_render"] == {"request_id": None}
    requested(output[at+3:at+5], "unrelated-output", 7, ["content_error"], "declined")
    assert len(output) == at+5
    old = {**hello, "features": []}
    legacy_raw, legacy = run(binary, [old, render("many"), render("s"), render("raw-error")])
    assert [f["type"] for f in legacy] == ["view", "view", "view", "content_error"]
    assert legacy[2]["content_render"] == {"request_id": "fixture-placeholder"}
    fail_raw, refused = run(binary, [hello, upgrade, render("one")], status=1)
    assert [f["type"] for f in refused] == ["capabilities", "content_render_ack_ready"]
    concurrent = 0
    if nohttp:
        steps = [render("concurrent", f"concurrent-{i}") for i in range(24)]
        _, co = run(binary, [hello, upgrade, *steps])
        assert len(co) == 2 + 24 * 9
        for i in range(24):
            group = co[2+i*9:2+(i+1)*9]
            rid = f"concurrent-{i}"
            kinds = [f["type"] for f in group[:-1]]
            assert kinds.count("content_error") == 4
            assert kinds.count("view") == 4
            requested(group, rid, 7, kinds, "error")
            concurrent += 1
    data = raw + legacy_raw + fail_raw
    print(f"cases={len(cases)} frames={len(output)+len(legacy)+len(refused)} "
          f"bytes={len(data)} raw_sha256={hashlib.sha256(data).hexdigest()} "
          f"concurrent={concurrent}")

if __name__ == "__main__":
    compare_peer(sys.argv[1], len(sys.argv) == 3 and sys.argv[2] == "nohttp")
