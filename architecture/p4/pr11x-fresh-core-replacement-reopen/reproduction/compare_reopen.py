#!/usr/bin/env python3
"""PR11x: compare fresh selected Core state with the fixed positive PR11w image.

Only reads a private, closed synthetic SQLite image and a bounded JSON receipt.
The selected donor seed is anchored to independent stock-read pins; no expected
value is obtained from the runtime report. This does not launch or authorize a
runtime, and the caller must separately observe the read-only process boundary.
"""
import re

from compare_projection import COMPACTED, FIXTURE, exact_row
from loopback_probe import must
from verify_committed_http_db import decode, existing_db, file_sha, uid
from verify_restart_chain import snapshot
from verify_usage_provenance import PINS, canonical_sha


def no_sidecars(cold):
    existing_db(cold)
    for suffix in ("-wal", "-shm", "-journal"):
        side = cold.with_name(cold.name + suffix)
        must(not side.exists() and not side.is_symlink(), "closed copy has a SQLite sidecar")


def expected_snapshot(cold, seed, expected, cold_receipt):
    """Use preexisting stock donor pin and verified PR11w physical terminal."""
    must(all(expected[k] == v for k, v in FIXTURE.items()), "wrong declared synthetic case")
    pin_set = [pins for pins in PINS.values() if pins["seed"] == canonical_sha(seed)]
    must(len(pin_set) == 1, "donor seed not from an independent native stock read")
    usage = seed["usage"]
    must(canonical_sha(usage) == pin_set[0]["usage"] and
         usage["session_id"] == expected["session_id"] and usage["revision"] == 8 and
         usage["latest_turn_id"] == seed["last_history_turn"] and
         len(usage["requests"]) == 1 and usage["requests"][0]["usage"] is None and
         seed["interrupted_turns"] == [],
         "old usage provenance or interruption state differs")
    conv = seed["conversation"]
    must(conv["revision"] == {"session_seq": 8, "history_revision": 2} and
         conv["model_context"] == [] and
         len(conv["messages"]) == 2 and canonical_sha(conv["messages"]) == expected["seed_rows_sha256"],
         "invalid pinned seed history, context or old sequence")
    no_sidecars(cold)
    actual, head, opens, terminals, facts = snapshot(cold)
    must(actual == expected["db_sha256"] == cold_receipt["independent_checkpointed_image_sha256"] and
         len(opens) == len(terminals) == 1 and not facts and
         (cold_receipt["physical_opens"], cold_receipt["physical_terminals"], cold_receipt["physical_facts"]) == (1, 1, 0),
         "closed copy not the independently confirmed PR11w image")
    seq, rid, frame = terminals[0]
    opened_id, execution_id, terminal_id = opens[0][1:4]
    env = decode(frame[48:])
    t = env["body"]
    attr = t["binding"]["attribution"]
    turn = attr["agent"]["turn_id"]
    uid(turn)
    must(head[2:8] == tuple(expected[k] for k in ("scope", "log_id", "session_id", "generation",
                                                   "base_history_revision", "base_seal_sha256")) and
         head[-2:] == (seq, 3) and seq == 1 and rid == terminal_id and
         t["binding"]["operation_id"] == terminal_id and t["binding"]["opened_record_id"] == opened_id and
         attr["execution_id"] == execution_id and attr["agent"]["session_id"] == expected["session_id"] and
         t["version"] == 2 and t["expected"] == {"session_seq": 0, "history_revision": 2} and
         t["history"]["kind"] == "replace" and t["history"]["context_effect"] == COMPACTED["kind"] and
         canonical_sha(t) == env["body_sha256"] == cold_receipt["terminal_body_sha256"] and
         turn != seed["last_history_turn"],
         "confirmed replacement or new turn identity differs")
    user, assistant = t["history"]["messages"]
    admitted = decode(opens[0][5][32:])["input"]
    IDs = (*exact_row(user, "User", "user", FIXTURE["input"]),
           *exact_row(assistant, "Assistant", "model", FIXTURE["assistant"]))
    old_ids = {v for m in conv["messages"] for v in [m["id"], *(p["part_id"] for p in m["parts"])]}
    must(user == admitted and len(set(IDs)) == 4 and old_ids.isdisjoint(IDs) and
         canonical_sha([user, assistant]) == cold_receipt["canonical_history_sha256"] and
         canonical_sha(turn) == cold_receipt["last_history_turn_sha256"],
         "recovered canonical rows or exact admitted input IDs differ")
    no_sidecars(cold)
    return {
        "canonical_history_sha256": canonical_sha([user, assistant]),
        "canonical_model_context_sha256": canonical_sha([COMPACTED]),
        "usage_sha256": canonical_sha(usage),
        "last_history_turn_sha256": canonical_sha(turn),
        "interrupted_turns_sha256": canonical_sha(seed["interrupted_turns"]),
        "history_revision": head[-1],
        "session_seq": seq,
    }


def compare_reopen(cold, seed, expected, cold_receipt, fresh_receipt):
    want = expected_snapshot(cold, seed, expected, cold_receipt)
    must(fresh_receipt == fresh_receipt.resolve(strict=True) and fresh_receipt.is_file(),
         "not a canonical private test receipt")
    with fresh_receipt.open("rb") as f:
        raw = f.read(2049)
    must(len(raw) <= 2048, "unexpected private report size")
    got = decode(raw)
    must(isinstance(got, dict) and set(got) == set(want) and
         all(type(got[k]) is int for k in ("session_seq", "history_revision")) and
         all(isinstance(got[k], str) and re.fullmatch(r"[0-9a-f]{64}", got[k])
             for k in want if k.endswith("_sha256")) and got == want,
         "fresh selected Core differs from independently verified state")
    no_sidecars(cold)
    must(file_sha(cold) == expected["db_sha256"], "read-only SQLite image bytes changed")
    return dict(format="pr11x-fresh-core-vs-independent-closed-image-v1",
                matched_projection_fields=len(want), history_rows=2, history_revision=3, session_seq=1,
                exact_canonical_history_and_identities=True, context_is_exact_compaction_marker=True,
                retained_legacy_usage_and_original_provider_null=True, legacy_request_count=1,
                last_history_turn_is_replacement_not_legacy_usage_turn=True, interruptions=0,
                closed_copy_bytes_unchanged=True, sqlite_sidecars_absent=True)
