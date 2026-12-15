"""Compare two synthetic ARCH150_TRACE files (Python 3.10+)."""
import collections
import json
from pathlib import Path
import sys

WRAPPERS = {"single", "multi", "chain", "toml", "directory", "alias"}
CONTROLS = {"plain", "empty", "role"}


def rows(path):
    items = [json.loads(r) for r in Path(path).read_text().splitlines()]
    assert collections.Counter(r[0] for r in items) == {
        "file": 63, "section": 32, "components": 2, "reject": 6, "server": 1
    }
    assert {tuple(r[1:3]) for r in items if r[0] == "file"} == {
        (route, i) for route in WRAPPERS | CONTROLS for i in range(7)
    }
    assert {tuple(r[1:3]) for r in items if r[0] == "section"} == {
        (kind, i) for kind in ("modes", "models", "providers", "reasoning") for i in range(8)
    }
    assert {r[1] for r in items if r[0] == "components"} == {0, 1}
    assert {r[1] for r in items if r[0] == "reject"} == set(range(6))
    return items


def compare(before, after):
    mismatch = collections.Counter()
    changed_sources = collections.Counter()
    order_only = 0
    for a, b in zip(before, after, strict=True):
        kind = a[0]
        assert kind == b[0]
        if kind == "server":
            assert a[1] == b[1] == {"parent": ["before_context"], "mine.id": []}
            assert len(a[2]) == len(b[2]) == 2
            for x, y in zip(a[2], b[2], strict=True):
                x, y = x.copy(), y.copy()
                assert x.pop("hook_events") == a[1]
                assert y.pop("hook_events") == {"mine.id": []}
                assert x == y and x["hooks"] == []
                assert json.dumps(x) == json.dumps(y)
            assert a[3] == a[1]
            assert b[3] == {"mine.id": [], "parent": ["before_model"]}
            mismatch[kind] += 1
            continue
        if kind != "file":
            assert json.dumps(a) == json.dumps(b)
            if kind == "section":
                _, key, i, error, doc = a
                assert doc["untouched"] is True
                assert (error is None) == (i < 3)
                if error:
                    label = {"modes": "modes", "reasoning": "model reasoning"}.get(
                        key, "model catalogue"
                    )
                    assert error == label + " must be an object"
                    raw = doc["models"]["fake"]["reasoning"] if key == "reasoning" else doc[key]
                    assert raw == [None, [], False, 1, "a"][i-3]
                elif key == "modes":
                    assert doc[key] == {"day": {"title": "local"}}
                elif key == "reasoning":
                    assert doc["models"]["fake"]["reasoning"] == (
                        {"old": 1, "effort": "low"} if i == 2 else {"effort": "low"}
                    )
                else:
                    assert set(doc[key]) == {"fake"}
                    assert doc[key]["fake"]["reasoning"]["effort"] == "low"
            if kind == "components":
                assert a[2]["components"] == {}
            continue
        assert a[:6] == b[:6] and len(a[7]) == len(b[7]) == 2
        _, route, i, local, initial, expected, observed, saves = b
        assert expected == observed, (route, i, expected, observed)
        if route in CONTROLS:
            assert a == b and a[6] == expected
            continue
        assert route in WRAPPERS
        if expected != a[6]:
            mismatch[kind] += 1
        for old, new in zip(a[7], saves, strict=True):
            old_text, new_text = old, new
            old, new = json.loads(old_text), json.loads(new_text)
            assert old_text == json.dumps(old, ensure_ascii=False, indent=2)
            assert new_text == json.dumps(new, ensure_ascii=False, indent=2)
            order_only += old == new and old_text != new_text
            assert old["modules"].pop("hook_events", None) == initial
            assert ("hook_events" in new["modules"]) == (local is not None)
            assert json.dumps(new["modules"].pop("hook_events", None)) == json.dumps(local)
            assert old == new, (route, i)
            assert json.dumps(old) == json.dumps(new), (route, i)
            assert new["modules"]["hooks"] == []
            changed_sources[kind] += initial != local
        # A new key is inherited in every variant. The test concerns edits
        # to existing keys and deletion of a previously inherited entry.
        assert observed["fresh"] == ["before_stop"]
        assert observed["shared"] == (local or {}).get("shared", ["before_model"])
        assert observed["parent"] == (local or {}).get("parent", ["before_context"])
        assert ("old" in observed) == ("old" in (local or {}))
    assert mismatch == {"file": 36, "server": 1}
    assert changed_sources == {"file": 76} and order_only == 8
    return mismatch, changed_sources


def check(before, after):
    mismatch, changes = compare(rows(before), rows(after))
    print("prior mismatches:", dict(mismatch), "-> 0; filter order only: 8; filter values changed:", dict(changes))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("run python3 compare.py BEFORE AFTER with assertions enabled")
    check(*sys.argv[1:])
