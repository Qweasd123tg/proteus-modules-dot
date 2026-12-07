#!/usr/bin/env python3
"""PR11w: compare the private native readback before close with a separate,
read-only physical V2 fold after close. Expects a trusted old donor and the
positive report from the unchanged PR11v verifier. No runtime, writes or I/O
outside the three local fixtures; only bounded digests/flags leave this check.
"""
from contextlib import closing
import re
import sqlite3

from loopback_probe import must
from verify_committed_http_db import decode, existing_db, file_sha, uid
from verify_selected_replacement import canonical_digest

FIXTURE = {"input": "Продолжим 🌱", "assistant": "Новая ветка: café", "output": "Готово ✓"}
COMPACTED = {"kind": "history_compacted"}


def exact_row(actual, role, provenance, text):
    # Message + part IDs are fresh UUIDs; all other fields are predetermined.
    parts = actual["parts"]
    must(len(parts) == 1, "fixture must contain one canonical text part")
    part = parts[0]
    uid(actual["id"])
    uid(part["part_id"])
    must(actual == {
        "id": actual["id"], "role": role, "phase": None, "name": None,
        "tool_call_id": None, "metadata": None, "parts": [{
            "part_id": part["part_id"], "provenance": provenance,
            "scope": "conversation", "payload": {"Text": {"text": text}}
        }]
    }, "canonical row differs from the known independent plain-text case")
    return actual["id"], part["part_id"]


def compare_projection(cold, seed, expected, receipt, native_path):
    must(all(expected[k] == v for k, v in FIXTURE.items()),
         "this comparator accepts only the selected predeclared Unicode case")
    must(receipt["before_rows"] == receipt["after_rows"] == 2
         and receipt["physical_opens"] == receipt["physical_terminals"] == 1
         and receipt["physical_facts"] == 0 and receipt["history_replaced_not_appended"] is True
         and receipt["context_effect"] == COMPACTED["kind"],
         "upstream check did not confirm the selected physical V2 replace")
    must([receipt["old_revision"], receipt["new_revision"]] == [2, 3]
         and seed["conversation"]["revision"] == {"session_seq": 8, "history_revision": 2} and seed["conversation"]["model_context"] == []
         and canonical_digest(seed["conversation"]["messages"]) == expected["seed_rows_sha256"],
         "wrong independent old donor or context")
    # Re-read only the one terminal body, never an uncheckpointed image. Its
    # exact outer physical frame, owner and opening were checked by PR11v.
    existing_db(cold)
    must(file_sha(cold) == expected["db_sha256"] == receipt["independent_checkpointed_image_sha256"],
         "not the image previously verified")
    with closing(sqlite3.connect(cold.as_uri()+"?mode=ro&immutable=1", uri=True, timeout=1)) as con:
        con.execute("PRAGMA trusted_schema=OFF")
        [(seq, frame)] = con.execute("SELECT sequence,payload FROM main.journal").fetchall()
    env = decode(frame[48:])
    t = env["body"]
    got = canonical_digest(t)
    must(seq == 1 and got == env["body_sha256"] == receipt["terminal_body_sha256"]
         and t["history"]["context_effect"] == COMPACTED["kind"], "physical V2 body changed")
    user, assistant = t["history"]["messages"]
    new_ids = (*exact_row(user, "User", "user", FIXTURE["input"]),
               *exact_row(assistant, "Assistant", "model", FIXTURE["assistant"]))
    old_ids = {v for m in seed["conversation"]["messages"] for v in [m["id"], *(p["part_id"] for p in m["parts"])]}
    must(len(set(new_ids)) == 4 and old_ids.isdisjoint(new_ids), "seed IDs reused in selected fresh pair")
    must(t["output"] == {"text": FIXTURE["output"], "metadata": None}, "typed fixture output differs")
    turn = t["binding"]["attribution"]["agent"]["turn_id"]
    uid(turn)
    must(turn != seed["last_history_turn"], "old turn reused")
    projection = {
        "canonical_history_sha256": canonical_digest([user, assistant]),
        "canonical_model_context_sha256": canonical_digest([COMPACTED]),
        "last_history_turn_sha256": canonical_digest(turn),
        "typed_output_sha256": canonical_digest(t["output"]),
        "terminal_body_sha256": got,
        "session_seq": seq,
        "history_revision": receipt["new_revision"],
    }
    must(projection["canonical_history_sha256"] == receipt["canonical_history_sha256"]
         and projection["last_history_turn_sha256"] == receipt["last_history_turn_sha256"],
         "cold projections differed")
    must(native_path == native_path.resolve(strict=True) and native_path.is_file() and
         native_path.stat().st_size <= 2048, "expected bounded private native projection")
    native = decode(native_path.read_bytes())
    must(set(native) == set(projection) and
         all(type(native[k]) is int for k in ("session_seq", "history_revision")) and
         all(isinstance(native[k], str) and re.fullmatch(r"[0-9a-f]{64}", native[k])
             for k in projection if k.endswith("_sha256")) and native == projection,
         "native and independently folded cold projection differ")
    must(file_sha(cold) == expected["db_sha256"], "closed image changed during comparison")
    return dict(format="pr11w-native-before-close-vs-independent-cold-v1",
                canonical_history_and_identities_match=True,
                confirmed_terminal_and_typed_output_match=True,
                exact_unicode_without_normalization=True,
                model_context_before=0, model_context_after=1,
                last_history_turn_matches=True, matched_projection_fields=len(projection),
                history_revision=projection["history_revision"], session_seq=seq)
