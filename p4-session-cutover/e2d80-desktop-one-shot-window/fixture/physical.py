"""Independent stage/read of the disposable E65 synthetic receiver. No Desktop launcher."""
import hashlib
import json
from pathlib import Path
import sys

RECOVERY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECOVERY / "pr11e2e78-desktop-oracle"))
from stage_fixture import (APP, E77, RUNNER_SHA, dig, need, receiver_fingerprint,
                           require_loopback_only, synthetic_root)

MARKER = "e80-desktop-selected-once"
TEMPLATE = RECOVERY / "pr11e2e75-model-tap/witness.py"
TEMPLATE_SHA = "ee2ed4e824061bafdd161aa3ce12c72c487177aef3e8b7fac4e427569fa74609"


def install_marked_reference(root, reference, reference_sha):
    # Same exact adapter and filename as E78. Only the finite classifier
    # allows a new string; model, inputs and outputs remain unchanged.
    synthetic_root(root)
    require_loopback_only()
    source = TEMPLATE.read_bytes()
    need(hashlib.sha256(source).hexdigest() == TEMPLATE_SHA, "changed relay/source")
    wrapper = root / "e76-probe-model"
    tap = root / "e76-model-invocations.jsonl"
    with wrapper.open("xb") as out:
        trailer = (f"\nif __name__ == '__main__':\n    MODEL_MARKERS = frozenset({[MARKER]!r})\n"
                   f"    raise SystemExit(relay(*{(str(reference), reference_sha, str(tap))!r}))\n").encode()
        out.write(b"#!/usr/bin/python3 -I\n" + source + trailer)
    wrapper.chmod(0o700)
    tap.touch(mode=0o600, exist_ok=False)
    return wrapper, tap


def read_tap(tap):
    with tap.open("rb") as f:
        raw = f.read((1 << 20) + 1)
    need(len(raw) <= 1 << 20 and (not raw or raw.endswith(b"\n")), "partial or oversized model tap")
    lines = raw.splitlines(keepends=True)
    labels = [json.loads(row) for row in lines]
    need(all(row in ({"labels": []}, {"labels": [MARKER]}) for row in labels), "unknown canary tap labels")
    return lines, labels


def prefix_sha(lines, count):
    return hashlib.sha256(b"".join(lines[:count])).hexdigest()


def inventory(root, profile):
    cfg = profile.parent
    entries = list((cfg / "sessions").rglob("session.json"))
    return sorted(str(p.relative_to(root)) for p in entries)


def pref_storage(root, profile):
    cfg = profile.parent
    entries = [*(cfg / "model-selections").glob("*.json"),
               *(cfg / "sessions").rglob("model-selection.json")]
    need(all(p.resolve(strict=True) == p for p in entries), "noncanonical model selection")
    return {str(p.relative_to(root)): dig(p) for p in entries}


def baseline(root, staged, snapshot, relay, tap):
    lines, labels = read_tap(tap)
    need(labels == [{"labels": []}] * staged["model_seed_count"] and bool(labels),
         "unexpected selected turn during staging")
    need(snapshot[0]["current"] == {"history_revision": staged["revision"], "session_seq": staged["receiver"]["seq"]},
         "baseline receiver provenance changed")
    profile = Path(staged["profile"])
    return {"marker": MARKER, "tap_prefix_sha256": prefix_sha(lines, len(lines)),
            "relay_sha256": dig(relay),
            "fact_count": len(snapshot[4]), "terminal": snapshot[0],
            "raw_control_hex": snapshot[5].hex(),
            "inventory": inventory(root, profile), "model_selections": pref_storage(root, profile),
            "custody_names": sorted(p.name for p in (root / "runtime/state/session-cutover-v1").iterdir())}


def checked_tap(lines, rows, before, prefix, advance):
    need(len(rows) == before + advance, "not exactly the expected count of physical fake model frames")
    need(prefix_sha(lines, before) == prefix, "fake-model seed bytes changed")
    need(rows[:before] == [{"labels": []}] * before
         and rows[before:] == [{"labels": [MARKER]}] * advance,
         "physical model tap lacks the fixed selected marker")


def rebuild_old(staged, info, current):
    # Reconstruct the old physical snapshot from the postflight's preserved
    # prefix, with seed Control validated against the exact original digest.
    seq = staged["receiver"]["seq"]
    n = info["fact_count"]
    need(type(n) is int and 0 <= n <= len(current[4]) and 0 < seq
         and info["terminal"]["current"] == {"history_revision": staged["revision"], "session_seq": seq},
         "invalid seed receipt")
    old = (info["terminal"], current[1], current[2][:seq], current[3][:seq],
           current[4][:n], bytes.fromhex(info["raw_control_hex"]))
    need(receiver_fingerprint(old) == staged["receiver"]["fingerprint"], "physical seed history was replaced")
    return old


def read_physical(root, staged, manifest, *, advance, next_rows=None):
    # The verifier is never the writer; no faked hints from the HTTP ACK.
    synthetic_root(root)
    require_loopback_only()
    need(dig(E77 / "runner.py") == RUNNER_SHA, "independent physical reader changed")
    sys.path.insert(0, str(E77))
    from runner import helpers
    from oracle import committed_literal, one_terminal
    _, _, _, e63, up = helpers()
    info = staged["e80"]
    need(info["marker"] == MARKER, "wrong fixed canary")
    profile = Path(staged["profile"])
    control, receiver, tap = [Path(p) for p in (staged["receiver"]["control"], staged["receiver"]["root"],
                                                staged["model_tap"])]
    relay = root / "e76-probe-model"
    need(all(root in p.parents and p.resolve(strict=True) == p for p in (profile, control, receiver, tap, relay)),
         "physical slot escaped the bench")
    need(dig(relay) == info["relay_sha256"], "model relay bytes changed")
    need(inventory(root, profile) == info["inventory"] and pref_storage(root, profile) == info["model_selections"]
         and sorted(p.name for p in (root / "runtime/state/session-cutover-v1").iterdir()) == info["custody_names"],
         "ordinary session inventory/model selection/custody changed")
    for path, sha in staged["immutable_paths"].items():
        p = Path(path)
        # The staged Control itself is checked by E63+one_terminal on a write
        # and byte-for-byte otherwise. No other protected path is skipped.
        need(root in p.parents and p.resolve(strict=False) == p, "protected path escaped the bench")
        if p != control or not advance:
            need((dig(p) if p.is_file() else None) == sha, "donor, sibling, or custody bytes changed")
    app = root / "xdg-config" / APP
    for p, pin in [(app / "preferences.json", staged["prefs_sha256"]),
                   (app / f'restore-pilot-{manifest["logical_window"]}/admitted-window-v3.json',
                    staged["checkpoint_sha256"])]:
        need(p.resolve(strict=True) == p and dig(p) == pin, "protected preferences/checkpoint changed")
    frames, rows = read_tap(tap)
    checked_tap(frames, rows, staged["model_seed_count"], info["tap_prefix_sha256"], advance)
    seq = staged["receiver"]["seq"] + advance
    actual = e63.durable(up, control, receiver, staged["selected"]["uuid"], seq)
    if advance:
        old = rebuild_old(staged, info, actual)
        disk_rows = staged["selected_history"] + committed_literal(actual)["history"]["messages"]
        need(next_rows is None or disk_rows == next_rows, "mounted rows differ from literal terminal body")
        one_terminal(old, actual, staged["selected_history"], disk_rows, MARKER)
    else:
        need(receiver_fingerprint(actual) == staged["receiver"]["fingerprint"], "seed receiver changed without a write")
    # This compact receipt describes an actual read; it does not claim that
    # its caller really performed native Desktop observation.
    return {"receiver": receiver_fingerprint(actual), "terminal": actual[0],
            "model": prefix_sha(frames, len(frames)), "model_calls": len(rows),
            "rows": disk_rows if advance else staged["selected_history"]}
