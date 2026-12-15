"""Compare two synthetic ARCH149_TRACE JSONL files (Python 3.11+)."""
import collections
import json
import sys
import tomllib
from pathlib import Path

ROUTES = {"toml", "json", "bootstrap", "dir", "overlay", "include", "role", "role_json", "nested", "link"}
LOCAL_EMPTY = {"toml", "overlay", "include", "role", "nested", "link"}


def rows(path):
    items = [json.loads(r) for r in Path(path).read_text().splitlines()]
    assert collections.Counter(r[0] for r in items) == {
        "round": 120, "shape": 12, "lists": 48, "server": 2
    }
    assert {tuple(r[1:4]) for r in items if r[0] == "round"} == {
        (route, i, step) for route in ROUTES for i in range(6) for step in (1, 2)
    }
    assert {tuple(r[1:3]) for r in items if r[0] == "shape"} == {
        (i, step) for i in range(6) for step in (1, 2)
    }
    assert {tuple(r[1:3]) for r in items if r[0] == "lists"} == {
        (i, n) for i in range(8) for n in (0, 1, 2, 7, 25, 63)
    }
    assert {r[1] for r in items if r[0] == "server"} == {"toml", "json"}
    return items


def rest(row):
    if row[0] == "shape":
        doc = tomllib.loads(row[-1])
        depth = int(row[1] == 5)
    else:
        doc = (json.loads if row[1].endswith("json") else tomllib.loads)(row[-1])
        depth = 2 if row[1] == "nested" else int(row[1].startswith("role"))
    active = doc
    for _ in range(depth):
        active = active["agent_control"]["roles"][0]["config"]
    local = active["modules"].pop("hook_events", None)
    if row[0] == "round":
        assert local == row[6]
    else:
        assert (local or {}) == row[4]
    return doc


def compare(before, after):
    mismatches = collections.Counter()
    source_only = collections.Counter()
    for a, b in zip(before, after, strict=True):
        kind = a[0]
        assert a[0] == b[0]
        if kind == "lists":
            assert a == b
            continue
        if kind == "round":
            assert a[:5] == b[:5]
            expected, old, new = a[4], a[5], b[5]
            local = {k: v for k, v in expected.items() if k != "parent"}
            explicit_empty = b[2] == 1 and b[1] in LOCAL_EMPTY
            assert b[6] == (local if local or explicit_empty else None)
            if b[1] == "include":
                assert expected["parent"] == ["before_model"]
            if b[2] == 2:
                assert local == {"audit.local": []}
            if old == expected and a != b:
                source_only["explicit empty" if explicit_empty else "format"] += 1
        elif kind == "shape":
            assert a[:4] == b[:4]
            expected, old, new = a[3], a[4], b[4]
            if b[1] in (1, 3, 4):
                assert "# local" in b[-1]
        else:
            assert a[:4] == b[:4] and a[2] == a[3]
            expected, old, new = a[2], a[4], b[4]
        if kind != "server":
            assert rest(a) == rest(b), (a[:3], rest(a), rest(b))
        if expected != old:
            mismatches[kind] += 1
        assert new == expected, (a[:3], expected, new)
    assert mismatches == {"round": 64, "shape": 12, "server": 1}, mismatches
    assert source_only == {"explicit empty": 12, "format": 5}, source_only
    return dict(mismatches), dict(source_only)


def check(base, fixed):
    different, source_only = compare(rows(base), rows(fixed))
    print(base, fixed, "typed mismatch", different, "-> 0; other changes:", source_only)


if __name__ == "__main__":
    assert len(sys.argv) == 3 and __debug__, "run python3 compare.py BEFORE AFTER"
    check(*sys.argv[1:])
