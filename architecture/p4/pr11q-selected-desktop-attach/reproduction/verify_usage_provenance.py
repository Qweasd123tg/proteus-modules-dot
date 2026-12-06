#!/usr/bin/env python3
"""Independent read-only oracle for the two fixed synthetic P4 donors and PR11o copies.

No worker launch, no migration, no external I/O. Pins are from separately
recorded native fixture receipts and the stock v2 storage responses, not
declared by the file under test. This oracle doesn't implement a product fold.
"""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import UUID


PINS = {
    "jsonl": {
        "wire": "087c599fe5460e0b51180e8be6824510bbc36e57e4b4d29a3e439750fa775347",
        "seed": "addf4724edccee970b9f57707be96617418bc2db35e5a241841aa6921603cd0e",
        "usage": "cef684455680b94cd237c0f32f647b65171c3ebc976c972bc2d0c0b84c59371d",
        "cold_db": "0ee6de240c8e8d7da380d60f88402cd6490c06523395c93f264547767e5eeba3",
    },
    "sqlite": {
        "wire": "f673359c0696acea8bda7ab9c6b562a443be9f6d25a2a9ce8b1b9f7e952aacb7",
        "seed": "6fb66e11a9cfd14630e7b9df8272abd0050d8453eeb08ca6152ccbf3dff975cf",
        "usage": "5b5eca393fb901a970bedf0368b0b3ffae2f922fd9eecd2f32553adc3595e024",
        "cold_db": "69ca3ad1795281511ece8462c89c7f8edaa289de5f767f27b3ef140eb314b057",
    },
}
TEXT_FIXTURE_ORDER = (
    "turn_opened", "history_mutated", "context_request_recorded",
    "context_response_recorded", "model_request_recorded", "model_response_recorded",
    "history_mutated", "turn_settled",
)
LIMIT = 128 * 1024


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def reject_duplicates(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def load(raw):
    return json.loads(raw, object_pairs_hook=reject_duplicates)


def read(path):
    require(not path.is_symlink() and path.is_file(), "expected plain fixture file")
    with path.open("rb") as fp:
        data = fp.read(LIMIT + 1)
    require(len(data) <= LIMIT, "unexpected fixture size")
    return data


def canonical_sha(value):
    # Exact for these strictly float-free seed/usage values only.
    def check(v):
        require(not isinstance(v, float), "requires native canonical digest for floats")
        if isinstance(v, dict):
            for x in v.values():
                check(x)
        elif isinstance(v, list):
            for x in v:
                check(x)
    check(value)
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                            separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def uuid(value):
    parsed = UUID(value)
    require(parsed.int != 0 and str(parsed) == value, "invalid fixture identity")
    return value


def read_stock(raw):
    replies = {}
    for line in raw.splitlines():
        row = load(line)
        req, res = row["request"], row["response"]
        require(req["id"] == res["id"] and "error" not in res, "stock RPC identity/error")
        if req["method"] == "initialize":
            continue
        require(req["method"] == "execute", "unknown stock call")
        params = req["params"]["params"]
        op = params["operation"]
        require(op not in replies, "duplicate stock call")
        replies[op] = (params, res["result"])
    require(set(replies) == {"open", "open_snapshot", "read_conversation", "read_usage",
                              "read_records", "release_snapshot"}, "stock operation set")
    snap = replies["open_snapshot"][1]["snapshot"]
    require(all(replies[op][0]["snapshot"] == snap for op in
                ("read_conversation", "read_usage", "read_records", "release_snapshot")),
            "stock reads crossed snapshots")
    page = replies["read_records"][1]["page"]
    require(page["snapshot"] == snap and page["next_after_seq"] is None,
            "stock records do not cover pinned snapshot")
    return snap, replies["read_conversation"][1]["conversation"], \
        replies["read_usage"][1]["usage"], page["records"]


def fold_one_legacy_fixture(session, records):
    require(tuple(r["entry"]["kind"] for r in records) == TEXT_FIXTURE_ORDER,
            "not the sealed ordinary text donor schema")
    require([r["session_seq"] for r in records] == list(range(1, 9))
            and all(r["session_id"] == session and r["schema_version"] == 21 for r in records),
            "mixed donor owner or sequence")
    require(len({uuid(r["record_id"]) for r in records}) == 8, "record identity not unique")
    opened, first_append, _, _, req, resp, checkpoint, settled = records
    turn = uuid(opened["turn_id"])
    require(all(r["turn_id"] == turn and r["thread_id"] == opened["thread_id"] for r in records),
            "this one-turn fixture contains a foreign turn")
    require(req["execution_id"] == resp["execution_id"] == opened["execution_id"],
            "model response belongs to a different execution")
    require(checkpoint.get("execution_id") is None and settled.get("execution_id") is None,
            "confused root history/settlement owner with execution")
    request, response = req["entry"]["payload"], resp["entry"]["payload"]
    require(uuid(request["exchange_id"]) == response["exchange_id"]
            and request["origin"] == "direct" and response["outcome"]["status"] == "response",
            "unexpected model request/response pairing")
    msg = request["request"]
    outcome = response["outcome"]["response"]
    require(req["timestamp_ms"] <= resp["timestamp_ms"], "inverted model timing")
    payload = checkpoint["entry"]["payload"]
    require(first_append["entry"]["payload"]["mutation"] == "append"
            and payload["mutation"] == "checkpoint" and not payload["tool_results"]
            and payload["compaction"] is None and settled["entry"]["payload"]["status"] == "success",
            "unexpected donor history mutation")
    require((payload["previous_revision"], payload["new_revision"]) == (1, 2),
            "unexpected historical revision progression")
    usage = dict(session_id=session, revision=settled["session_seq"], latest_turn_id=opened["turn_id"],
                 requests=[dict(exchange_id=request["exchange_id"], turn_id=req["turn_id"],
                    model=msg["model"], origin=request["origin"], started_at_ms=req["timestamp_ms"],
                    finished_at_ms=resp["timestamp_ms"], status="completed",
                    finish_reason=outcome["finish_reason"], usage=outcome["usage"],
                    message_count=len(msg["messages"]), tool_count=len(msg["tools"]),
                    reasoning_effort=msg["reasoning"]["effort"],
                    max_output_tokens=msg["limits"]["max_output_tokens"])])
    return usage, checkpoint["turn_id"], payload["messages"]


def cold_roles(db, pin, birth, old_turn, old_exchange):
    require(db.name == "conversation.sqlite" and db.resolve(strict=True) == db,
            "cold copy outside expected artifact")
    require(all(not db.with_name(db.name + suffix).exists()
                for suffix in ("-wal", "-shm", "-journal")), "not a standalone checkpointed copy")
    require(sha256(read(db)).hexdigest() == pin, "cold copy does not match prior native receipt SHA")
    with closing(sqlite3.connect(db.as_uri() + "?immutable=1&mode=ro", uri=True)) as c:
        c.execute("PRAGMA trusted_schema=OFF")
        require(c.execute("PRAGMA quick_check").fetchall() == [("ok",)], "cold copy integrity")
        [head] = c.execute("SELECT scope,log_id,session_id,generation,base_history_revision,"
                          "base_seal_sha256,sequence,history_revision FROM conversation_head")
        openings = list(c.execute("SELECT previous_seq,opened_id,execution_id,terminal_id,payload"
                                 " FROM conversation_open ORDER BY previous_seq"))
        facts = list(c.execute("SELECT open_seq,ordinal,payload FROM conversation_fact ORDER BY open_seq,ordinal"))
        terminals = list(c.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence"))
    require(head == (*(birth[key] for key in ("scope", "log_id", "session_id", "generation")),
             birth["boundary"]["history_revision"], birth["base_seal_sha256"], 2, 4),
            "cold copy session/generation/birth boundary differs")
    require(len(openings) == len(terminals) == 2 and len(facts) == 10, "not prior two-send control")
    seen_turns, seen_exchanges = {old_turn}, {old_exchange}
    for n, ((prev, oid, eid, tid, frame), (seq, record, tb)) in enumerate(zip(openings, terminals)):
        require((prev, seq, record) == (n, n + 1, tid), "dense turn sequence or identity changed")
        open_body = load(frame[32:])
        owner = open_body["binding"]
        agent = owner["attribution"]["agent"]
        new_turn = uuid(agent["turn_id"])
        require(agent["session_id"] == birth["session_id"] and owner["opened_record_id"] == oid
                and owner["operation_id"] == tid and owner["attribution"]["execution_id"] == eid
                and new_turn not in seen_turns,
                "new run reused the old historical turn id or typed owner differs")
        seen_turns.add(new_turn)
        terminal = load(tb[48:])["body"]
        require(terminal["binding"] == owner and terminal["history"]["kind"] == "append",
                "new terminal changed typed turn owner or is not an append")
        run_facts = [(i, load(blob[32:])) for owner_seq, i, blob in facts if owner_seq == n]
        model = [(i, v) for i, v in run_facts if v["kind"] == "journal"
                 and v["entry"]["kind"] in ("model_request_recorded", "model_response_recorded")]
        require([v["entry"]["kind"] for _, v in model] ==
                ["model_request_recorded", "model_response_recorded"],
                "new model pair not recorded in order")
        request, response = [v["entry"]["payload"] for _, v in model]
        exchange = uuid(request["exchange_id"])
        require(exchange == response["exchange_id"] and exchange not in seen_exchanges
                and response["outcome"]["status"] == "response",
                "new model response reused old exchange or mismatched the current request")
        seen_exchanges.add(exchange)
        require(request["request"]["model"] == {"provider": "fake", "model": "fake-tool-model"},
                "new turn not attributed to its actual admitted fixture model")
        require(all(set(v) == {"kind", "entry"} and set(v["entry"]) == {"kind", "payload"}
                    for _, v in model), "review the model fact clock coverage of this fixture")
    require(sha256(read(db)).hexdigest() == pin, "read-only cold evidence changed")
    return len(seen_turns) - 1


def verify(backend, prepared, stock, cold_db):
    pins = PINS[backend]
    root = prepared / backend
    raw = read(stock / f"{backend}.wire.ndjson")
    require(sha256(raw).hexdigest() == pins["wire"], "wrong stock transcript SHA")
    snap, conversation, stock_usage, records = read_stock(raw)
    portable = load(read(root / "ordered-export.json"))
    birth = load(read(root / "verified-birth.stock-witness.json"))
    seed = load(read(root / "canonical-seed.stock-witness.json"))
    session = uuid(snap["session"]["session_id"])
    require([r["legacy_record"] for r in portable["rows"]] == records,
            "ordered compatibility evidence does not carry exact stock typed rows")
    folded, old_turn, old_messages = fold_one_legacy_fixture(session, records)
    require(folded == stock_usage == seed["usage"] and canonical_sha(folded) == pins["usage"],
            "usage is not exactly reconstructed from donor records")
    require(conversation == seed["conversation"] and conversation["messages"] == old_messages
            and conversation["model_context"] == []
            and seed["last_history_turn"] == old_turn and seed["interrupted_turns"] == [],
            "seed lost history pointer or other stock projection")
    require(canonical_sha(seed) == birth["canonical_seed_sha256"] == pins["seed"],
            "seed SHA differs from independently witnessed SHA")
    require(snap["revision"] == conversation["revision"] == {"session_seq": 8, "history_revision": 2}
            and birth["boundary"] == {"session_seq": 0, "history_revision": 2}
            and birth["session_id"] == session, "source and destination sequence namespaces confused")
    row, = folded["requests"]
    require(row["model"] == {"provider": "fixed-fixture", "model": "fixture"}
            and row["usage"] is None and row["finish_reason"] == "Stop", "stock model or usage changed")
    count = cold_roles(cold_db, pins["cold_db"], birth, old_turn, row["exchange_id"])
    return dict(source=backend, stock_wire_sha256=pins["wire"],
                full_imported_usage_sha256=pins["usage"], seed_sha256=pins["seed"],
                old_source_seq=8, old_usage_revision=8, old_history_revision=2,
                source_usage_open_seq=1, source_usage_request_seq=5,
                source_usage_response_seq=6, source_history_checkpoint_seq=7,
                source_usage_settled_seq=8, destination_birth_ordinal=0,
                old_model="fixed-fixture/fixture", provider_usage_absent_not_zero=True,
                old_last_history_turn_verified=True, old_usage_fields_exact=True,
                subsequent_native_turns_with_distinct_ids=count,
                subsequent_model="fake/fake-tool-model",
                subsequent_model_pair_has_legacy_usage_timestamps=False,
                cold_destination_sha256=pins["cold_db"], modifies_artifacts=False)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("stock_transcripts", type=Path)
    parser.add_argument("native_cold_copies_root", type=Path)
    args = parser.parse_args()
    rows = []
    for backend in ("jsonl", "sqlite"):
        [db] = args.native_cold_copies_root.glob(f"{backend}-*/qa-read-only-snapshot/*/*/conversation.sqlite")
        rows.append(verify(backend, args.prepared, args.stock_transcripts, db.resolve(strict=True)))
    print(json.dumps(dict(oracle="p4-prepared-usage-provenance/v1",
                          native_source_reports_from="PR11e stock readers",
                          later_native_destination_from="PR11o prior selected two sends",
                          PR11p_live_usage_parity_proved=False, cohorts=rows), indent=2))


if __name__ == "__main__":
    main()
