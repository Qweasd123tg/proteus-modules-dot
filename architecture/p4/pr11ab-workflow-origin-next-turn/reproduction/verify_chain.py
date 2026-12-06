"""Read three sealed synthetic run directories. Stdout is an aggregate receipt, not raw captures."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

ORIGIN = "6c0ab35896e324a578f9ea1beaa451851f604a002d90c37b4d3a9a6beb30dd77"
CORES = ("a1fbf6237a082629bd7c674c0ee144fb017501688a70844b66c2e7ee4aa7ae2b",
         "b0cfd1eb3fb91bdba2eb962c19a730c8446c587f210b6f777af2f31d7dbb0efc",
         "ba00b65b57bff74f581b8e89c45ed8aa08abb130f9f4c81de6f63e9ecc6b43ea")
FORMATS = ("pr11z-selected-workflow-terminal-replacement/v1", "pr11ab-workflow-fresh-core-reopen/v1",
           "pr11ab-workflow-origin-fresh-next-turn/v1")
COHORTS = ("jsonl", "sqlite")
ROUTE = {"route": "/send", "workflow_calls": 1, "verified_readback": True}
KINDS = ["context_request_recorded", "context_response_recorded", "model_request_recorded", "model_response_recorded", "checkpoint"]
MARKER = [{"kind": "history_compacted"}]


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sig(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(obj):
    return sig(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode())


def read(p):
    require(p.absolute() == p.resolve(strict=True) and p.is_file() and p.stat().st_size <= 1 << 20, "not a small ordinary fixture file")
    return p.read_bytes()


def unique(rows):
    require(len(dict(rows)) == len(rows), "duplicate JSON fields")
    return dict(rows)


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def only(paths):
    items = list(paths)
    require(len(items) == 1, "expected one matching synthetic fixture")
    return items[0]


def image(root, domain):
    p = only((root / domain).glob("*/*/conversation.sqlite"))
    require(list(p.parent.iterdir()) == [p], "inspection requires a checkpoint with no sidecars")
    return p


def rows(p):
    with closing(sqlite3.connect(p.resolve(strict=True).as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        return [list(db.execute("SELECT * FROM " + table + " ORDER BY " + order)) for table, order in (
            ("conversation_head", "singleton"), ("conversation_open", "previous_seq"), ("journal", "sequence"),
            ("conversation_fact", "open_seq,ordinal"))]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for flag in ("origin", "fresh", "next"):
        ap.add_argument("--" + flag, required=True, type=Path)
    for flag in ("fresh-sha", "next-sha"):
        ap.add_argument("--" + flag, required=True)
    a = ap.parse_args()
    files = {}
    def pin(p, expected=None):
        data = read(p)
        h = sig(data)
        require(h == files.setdefault(p, h) and (expected is None or h == expected), "pinned evidence contents differ")
        return data

    roots = [a.origin, a.fresh, a.next]
    pins = [ORIGIN, a.fresh_sha, a.next_sha]
    indices = [parse(pin(p / "index.json", h)) for p, h in zip(roots, pins)]
    for idx, fmt, core in zip(indices, FORMATS, CORES):
        require(idx["format"] == fmt and idx["core_sha256"] == core and [r["cohort"] for r in idx["results"]] == list(COHORTS), "wrong stage, executable or cohorts")
    z, x, y = indices
    require(x["prior_workflow_compaction_manifest_sha256"] == y["origin_sha256"] == ORIGIN and
            y["predecessor_sha256"] == a.fresh_sha, "manifest parent links differ")
    results = []
    for i, cohort in enumerate(COHORTS):
        dirs = [only(p.glob(cohort + "-*")) for p in roots]
        zc, xc, yc = dirs
        zr, xr, yr = [idx["results"][i] for idx in indices]
        for d, r in zip(dirs, (zr, xr, yr)):
            require(parse(pin(d / "result.json")) == r, "cohort result differs from its index")
        route = parse(pin(zc / "artifacts/workflow-replacement-route.json"))
        require(digest(route) == digest(ROUTE) == digest(zr["native_route"]), "missing real Workflow /send receipt")
        images = [image(d, sub) for d, sub in ((zc, "qa-read-only-snapshot"), (xc, "readonly-cold"),
                  (yc, "readonly"), (yc, "qa-read-only-snapshot"))]
        require(len({(p.stat().st_dev, p.stat().st_ino) for p in images}) == 4, "expected independent database files")
        origin_h = zr["sql"]["independent_checkpointed_image_sha256"]
        fresh_h = xr["mounted_read_image_sha256"]
        require(xr["input_checkpoint_sha256"] == origin_h and yr["source_snapshot_sha256"] == fresh_h and
                zr["closed_wal_bytes"] == xr["prior_closed_wal_bytes"] > 0, "image fingerprint chain differs")
        for p, h in zip(images, (origin_h, fresh_h, fresh_h, yr["independent_post_close_snapshot_sha256"])):
            pin(p, h)
        orig, fresh, before, after = map(rows, images)
        require(orig == fresh == before, "origin and cold-reader/cloned input SQL rows differ")
        heads, op, terminal, facts = orig
        endheads, endop, endterm, endfacts = after
        require(len(heads) == len(endheads) == len(op) == len(terminal) == 1 and not facts and
                heads[0][:-2] == endheads[0][:-2] and heads[0][-2:] == (1, 3) and endheads[0][-2:] == (2, 4) and
                len(endop) == len(endterm) == 2 and op == endop[:1] and terminal == endterm[:1], "physical preexisting lineage or append differs")
        env, later = [parse(row[2][48:]) for row in endterm]
        for e in (env, later):
            require(digest(e["body"]) == e["body_sha256"], "terminal inner digest mismatch")
        b0, b1 = env["body"], later["body"]
        require(b0["version"] == 2 and b0["history"]["kind"] == "replace" and b0["history"]["context_effect"] == "history_compacted" and
                b1["version"] == 1 and b1["history"]["kind"] == "append", "not terminal replacement followed by append")
        old, added = b0["history"]["messages"], b1["history"]["messages"]
        require(len(old) == len(added) == 2, "unexpected settled history size")
        want, final = old + [added[0]], old + added
        zlive = parse(pin(zc / "artifacts/replacement-projection.json"))
        cold = parse(pin(xc / "artifacts/fresh-replacement-core.json", xr["fresh_native_receipt_sha256"]))
        live = parse(pin(yc / "artifacts/replacement-next-turn.json", yr["native_receipt_sha256"]))
        cap = parse(pin(yc / "artifacts/replacement-next-turn-capture.json", yr["private_capture_sha256"]))
        require(zlive["canonical_history_sha256"] == cold["canonical_history_sha256"] == digest(old)
                and zlive["last_history_turn_sha256"] == cold["last_history_turn_sha256"] == digest(b0["binding"]["attribution"]["agent"]["turn_id"])
                and zlive["terminal_body_sha256"] == env["body_sha256"] and zlive["typed_output_sha256"] == digest(b0["output"])
                and zlive["canonical_model_context_sha256"] == cold["canonical_model_context_sha256"] == digest(MARKER), "fresh read lost Workflow projection")
        require([(f[1], f[2]) for f in endfacts] == [(1, n) for n in range(1, 6)], "unexpected fact count, owner or order")
        packed = [parse(f[3][32:]) for f in endfacts]
        require([f["entry"]["kind"] if f["kind"] == "journal" else f["kind"] for f in packed] == KINDS, "wrong ordered fact types")
        request, reply = (f["entry"]["payload"] for f in packed[2:4])
        require(request["exchange_id"] == reply["exchange_id"] and request["request"]["messages"] == want and
                reply["outcome"]["response"]["messages"] == packed[4]["messages"] == [added[1]] and
                cap == {"workflow_input_messages": want, "model_request_messages": want, "workflow_model_context": MARKER}, "actual inputs vs owned rows differ")
        require(live["final_history_sha256"] == digest(final) and live["model_request_messages_sha256"] == digest(want) and
                live["last_history_turn_sha256"] == digest(b1["binding"]["attribution"]["agent"]["turn_id"]) and
                live["final_model_context_sha256"] == digest(MARKER), "next native receipt differs from stored attempt")
        results.append({"cohort": cohort, "input_images_logically_equal": 3, "origin_rows": len(old),
                        "observed_model_input_rows": len(want), "final_rows": len(final), "ordered_facts": len(endfacts),
                        "old_open_terminal_byte_identical": True, "history_revision": [3,4], "owner_sequence": [1,2]})
    require(all(sig(read(p)) == h for p,h in files.items()), "evidence changed during verification")
    print(json.dumps({"format": "pr11ab-independent-joined-continuity/v1", "manifests": pins,
                      "pinned_files_unchanged": len(files), "results": results}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
