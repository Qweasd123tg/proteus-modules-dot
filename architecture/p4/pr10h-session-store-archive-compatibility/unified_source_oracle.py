"""Independently decode four synthetic legacy tool/history journals, without Core.

Only observations from a freshly copied schema-21 JSONL/SQLite fixture are used.
Never open a live user's journal or run a worker/model/hook here.  The native
conversion runner can import validate()/expected_select() before staging.
"""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3

CORE = "6e192e93f293ee3d77027da192dff073e4895840646f14430ef61d991b8b708d"
STORAGE = "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686"
PREFLIGHT = "807de120574f245403b49ee9af20822c3b15b357bd34fd688a76bf65e082406a"
MARKER = "8d76ef077804e6a447df0c830543423673470031678ea8fe740c1eec4b5f0eb3"
ENV = ("session_id", "record_id", "session_seq", "timestamp_ms", "execution_id", "thread_id", "turn_id")


def require(cond, msg):
    if not cond:
        raise AssertionError(msg)


def file_sha(p):
    require(p.is_file() and p.resolve() == p and not p.is_symlink(), "regular canonical file required")
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encode(x, sort_keys=False):
    # Independent serialization for this pinned fixture only. Preserve serde
    # field order for history hash; sort keys for canonical fact etag.
    def check(v):
        require(not isinstance(v, float) or v in (0.0, 1.0), "unsupported float in narrow synthetic oracle")
        if isinstance(v, dict):
            for child in v.values():
                check(child)
        if isinstance(v, list):
            for child in v:
                check(child)
    check(x)
    return json.dumps(x, ensure_ascii=False, sort_keys=sort_keys, separators=(",", ":"), allow_nan=False).encode()


def read_rows(copy, backend):
    path = copy / f"journal.{backend}"
    if backend == "jsonl":
        data = path.read_bytes()
        require(data.endswith(b"\n"), "incomplete JSONL frame")
        raw = [json.loads(line) for line in data.splitlines()]
        require(all(r["payload"]["storage"] == "inline" for r in raw), "synthetic donor must use inline payload")
        rows = [(r, r["kind"], r["payload"]["value"]) for r in raw]
    else:
        # Use mode=ro through a private copy so live committed WAL frames (if
        # nonempty) aren't ignored and only the copy creates lock sidecars.
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            db.execute("BEGIN")
            require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)], "source SQLite integrity")
            rows = []
            for seq, rid, payload in db.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence"):
                r = json.loads(payload)
                require((r["session_seq"], r["record_id"]) == (seq, rid), "SQLite row/entry identity disagrees")
                rows.append((r, r["entry"]["kind"], r["entry"]["payload"]))
    require(all(r["schema_version"] == 21 for r, _, _ in rows), "unsupported old journal schema")
    require([r["session_seq"] for r, _, _ in rows] == list(range(1, len(rows) + 1)), "unexpected source row order")
    require(len({r["record_id"] for r, _, _ in rows}) == len(rows), "duplicate source row identity")
    return rows


def stage_old_fixture(src, out, backend, kind):
    """Own regular copied files; later check() proves both original/copy SHA."""
    require(out == out.resolve() and not out.exists(), "fresh canonical output required")
    require(not out.is_relative_to(src) and not src.is_relative_to(out), "source copy path aliases source")
    report = json.loads((src / "result.json").read_bytes())
    require(report["backend"] == backend and report["scenario"] == ("after_hook_released" if kind == "control" else "crash_before_result"), "wrong fixture type")
    require(all(report["source_pins"][k] == v for k, v in {"core": CORE, "preflight": PREFLIGHT, "storage": STORAGE}.items()), "unexpected fixture producer")
    marker = src / "project" / "smoke.txt"
    require(file_sha(marker) == MARKER == report["durable_file_sha256"], "harmless marker differs")
    [manifest] = (src / "sessions").glob("*/*/session.json")
    donor = manifest.parent
    meta = json.loads(manifest.read_bytes())
    require(meta["journal_schema_version"] == 21 and meta["workspace_path"] == str(src / "project"), "fixture has unexpected workspace/schema")
    require(donor.parent.name == meta["workspace_path"].strip("/").replace("/", "|"), "workspace key mismatch")
    out = out / donor.parent.name / donor.name
    out.mkdir(mode=0o700, parents=True)
    ledger = donor.parent / f".{donor.name}.storage-control.json"
    files = [manifest, ledger]
    require(f"journal.{backend}" in report["canonical_hashes"], "missing canonical journal fingerprint")
    for name, digest in report["canonical_hashes"].items():
        require(name in (f"journal.{backend}", "journal.sqlite-wal", "journal.sqlite-journal"), "unexpected canonical journal filename")
        p = donor / name
        require(file_sha(p) == digest, "source changed since fixture receipt")
        files.append(p)
    protected = {}
    for f in files:
        original_hash = file_sha(f)
        dst = (out if f.parent == donor else out.parent) / f.name
        shutil.copyfile(f, dst, follow_symlinks=False)
        require(dst.stat().st_nlink == 1 and not os.path.samefile(f, dst), "file is not an independent copy")
        protected[f] = (dst, original_hash)

    def check():
        require(all(file_sha(f) == file_sha(d) == h for f, (d, h) in protected.items()), "canonical donor or copied file changed")
        require(file_sha(marker) == MARKER, "source marker changed")
    check()
    return out, report, protected, check


def expected_select(rows, backend, kind, checkpoint):
    """One dictionary per emitted source row, never two rows for a checkpoint plus binding."""
    selected = []
    message_view = []
    history_rev = 0
    counts = Counter()
    deferred = Counter()
    all_rows = []
    tags = []
    for old, tag, value in rows:
        payload = {}
        if tag == "history_mutated":
            require(value["compaction"] is None and value["new_revision"] == value["previous_revision"] + 1 == history_rev + 1, "unsupported legacy history")
            history_rev += 1
            m = value["messages"]
            if value["mutation"] == "append":
                message_view += m
            elif value["mutation"] == "checkpoint":
                require(m[:len(message_view)] == message_view, "committed prefix discarded in checked fixture")
                message_view = m.copy()
            else:
                raise AssertionError("unsupported mutation for synthetic oracle")
            payload["history"] = {k: value[k] for k in ("previous_revision", "new_revision", "mutation", "messages")}
            if value["tool_results"]:
                payload["bindings"] = value["tool_results"]
                counts["bindings"] += len(value["tool_results"])
        elif tag == "tool_call_recorded":
            phase = value["phase"]
            key = phase["phase"]
            require(key in ("requested", "resolved"), "wrong old call phase")
            payload[key] = dict(call=value["call"], **{k: v for k, v in phase.items() if k != "phase"})
            counts[key] += 1
        elif tag in ("tool_effect_recorded", "tool_result_recorded"):
            key = "effect" if tag == "tool_effect_recorded" else "presented_result"
            payload[key] = {"result": value["result"]}
            counts[key] += 1
            if key == "presented_result":
                # For this one bound call only, the legacy runtime records a
                # ToolResult and advances materialized history before the next
                # explicit checkpoint. Its persisted canonical message is
                # inspected below; this is not a general storage reducer.
                history_rev += 1
        elif tag == "turn_settled":
            payload["settled"] = {k: value[k] for k in ("status", "output", "error")}
            counts["settled"] += 1
        envelope = {k: old[k] for k in ENV}
        if payload:
            selected.append({"envelope": envelope, "components": payload})
        if tag == "turn_opened":
            require(value["base_history_revision"] == 0, "unexpected synthetic opening boundary")
            body = {"kind": "turn_opened", "base_history_revision": value["base_history_revision"]}
        elif "history" in payload:
            body = {"kind":"history",**payload["history"],"bindings":payload.get("bindings",[])}
        elif payload:
            [label] = payload
            body = {"kind":"tool","fact":{"kind":label,**payload[label]}}
        else:
            deferred[tag] += 1
            body = {"kind":"deferred","source_kind":tag}
        if tag == "hook_invoked" and "encoding" in value:
            # One old compact AfterTool Continue trace, with no references.
            # A logical journal hash covers the expanded typed row, not its
            # persisted wrapper. Reject any untested compact trace shape.
            trace = value["trace"]
            require(value["encoding"] == "shared_hook_messages_v1" and value["unchanged_output"] is True and
                    not value["messages"] and not value["references"] and trace["output"] is None and
                    trace["input"]["event"]["event"] == "after_tool", "unknown compact hook shape")
            value = {**trace, "output":trace["input"]["event"]}
        typed = {**envelope,"schema_version":old["schema_version"],"entry":{"kind":tag,"payload":value}}
        digest = hashlib.sha256(encode(typed, sort_keys=True)).hexdigest()
        tags.append(digest)
        all_rows.append({**envelope,"source_record_sha256":digest,"payload":body})
    final = kind == "control"
    require({**counts} == dict(bindings=1, requested=1, resolved=1, effect=1, **({"presented_result":1, "settled":1} if final else {})), "wrong reference lifecycle")
    seqs = [r["envelope"]["session_seq"] for r in selected]
    require(seqs == [2,7,8,9,10]+([12,13,16,17] if final else []), "expected one sorted output row per source")
    require(len({r["envelope"]["record_id"] for r in selected}) == len(seqs), "expected each source record exactly once")
    dual = selected[1]
    dual_fact = dual["components"]
    require(set(dual_fact) == {"history", "bindings"} and (dual_fact["history"]["previous_revision"],dual_fact["history"]["new_revision"]) == (1,2), "seq 7 did not exercise dual record")
    b, = dual_fact["bindings"]
    call = selected[2]["components"]["requested"]["call"]
    visible_calls = [p["payload"]["ToolCall"]["call"] for m in dual_fact["history"]["messages"] for p in m["parts"] if "ToolCall" in p["payload"]]
    require([call] == visible_calls and b["call_id"] == call["id"] and b["execution_call"] == call, "history tool binding does not identify recorded call")
    # This binding reserves the future result's message and part, NOT the
    # visible assistant ToolCall's IDs. Interrupted history has no such message.
    anchored = [m for m in message_view if m["id"] == b["message_id"]]
    if final:
        [m] = anchored
        [part] = [p for p in m["parts"] if p["part_id"] == b["part_id"]]
        require(part["payload"]["ToolResult"]["result"]["call_id"] == call["id"], "settled binding did not identify canonical result")
    else:
        require(not anchored, "source synthesized missing result at the cutoff")
    require(checkpoint["revision"] == dict(session_seq=len(rows), history_revision=history_rev) and checkpoint["history_messages"] == len(message_view), "history checkpoints differ")
    actual = hashlib.sha256(b"".join(hashlib.sha256(encode(m)).digest() for m in message_view)).hexdigest()
    require(checkpoint["ordered_history_sha256"] == actual, "canonical history comparison")
    source_typed = hashlib.sha256("".join(tags).encode()).hexdigest()
    require(source_typed == checkpoint["typed_records_sha256"], "typed source digest differs from old preflight")
    return selected, actual, len(message_view), all_rows, dict(deferred), source_typed, message_view


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-runs", required=True, type=Path)
    ap.add_argument("--run", required=True, type=Path)
    a = ap.parse_args()
    require(a.source_runs.is_absolute() and a.source_runs == a.source_runs.resolve() and a.run.is_absolute() and a.run == a.run.resolve(),
            "absolute canonical paths required")
    require(not a.run.exists() and not a.run.is_relative_to(a.source_runs) and not a.source_runs.is_relative_to(a.run), "independent fresh output needed")
    a.run.mkdir(mode=0o700)
    reports = []
    for backend in ("jsonl", "sqlite"):
        for kind in ("cut", "control"):
            case = f"{backend}-{kind}"
            out, rep, _, check = stage_old_fixture(a.source_runs / (case + "-final"), a.run / case, backend, kind)
            rows = read_rows(out, backend)
            records, h, n, ordered, deferred, source_typed, _ = expected_select(rows, backend, kind, rep["cold"])
            check()
            summary = dict(backend=backend, scenario=kind, selected_source_seq=[r["envelope"]["session_seq"] for r in records],
                           mixed_source_seq=[r["envelope"]["session_seq"] for r in records if "bindings" in r["components"]],
                           history_sha256=h, history_messages=n, source_typed_sha256=source_typed, ordered_row_count=len(ordered), deferred=deferred, old_original_unchanged=True)
            reports.append(summary)
            print(json.dumps(summary))
    with (a.run / "summary.json").open("x") as f:
        json.dump(reports, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
