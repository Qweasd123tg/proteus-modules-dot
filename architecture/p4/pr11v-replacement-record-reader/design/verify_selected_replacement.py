#!/usr/bin/env python3
"""Independent read-only oracle for one selected no-model V2 replacement.

Use with the inherited PR11t verifier modules and a separate, checkpointed
synthetic SQLite image made after orderly process exit. Never reads live DBs,
acquires a writer or performs a choice/startup/recovery operation.
"""
import argparse
import hashlib
import json
from pathlib import Path

from loopback_probe import must
from verify_committed_http_db import FORMAT, b64, canonical_json, decode, file_sha, pair, text, uid
from verify_restart_chain import snapshot

MAX_BODY = 1 << 20
BINDING_KEYS = ("scope", "log_id", "session_id", "generation", "base_history_revision", "base_seal_sha256")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical_digest(value):
    return sha(canonical_json(value))


def id_sets(rows):
    messages = set()
    parts = set()
    for row in rows:
        role = row["role"]
        must(role in ("User", "Assistant") and text(row, role).strip(), "not nonempty selected display text")
        mp = {p["part_id"] for p in row["parts"]}
        must(row["id"] not in messages and not parts.intersection(mp), "canonical identities repeat in history")
        messages.add(row["id"])
        parts.update(mp)
    return messages, parts


def replacement_fold(terminal, opening, seed, expected):
    must(set(terminal) == {"version", "binding", "expected", "history", "output"}
         and type(terminal["version"]) is int and terminal["version"] == 2, "not the closed V2 terminal shape")
    h = terminal["history"]
    must(set(h) == {"kind", "messages", "context_effect"} and h["kind"] == "replace"
         and h["context_effect"] == "history_compacted", "not an explicit terminal history replacement")
    rows = h["messages"]
    must(len(seed) == len(rows) == 2 and rows[0] == opening["input"]
         and text(rows[0], "User") == expected["input"]
         and text(rows[1], "Assistant") == expected["assistant"]
         and terminal["output"]["text"] == expected["output"],
         "replacement did not retain exact current input and fresh answer")
    old_messages, old_parts = id_sets(seed)
    new_messages, new_parts = id_sets(rows)
    must(old_messages.isdisjoint(new_messages) and old_parts.isdisjoint(new_parts),
         "dropped old canonical identities survived the replacement")
    return rows


def verify(db, seed, expected):
    # Pin the closed copy and the expected genesis independently of the Core
    # terminal. No facts, text reported by the live writer or opaque payload
    # become expected data automatically.
    must(set(expected) == set(BINDING_KEYS) | {"db_sha256", "seed_rows_sha256", "input", "assistant", "output"},
         "missing independent fixture expectations")
    must(len(seed) == 2 and canonical_digest(seed) == expected["seed_rows_sha256"],
         "not the independently pinned two-row canonical seed")
    must(file_sha(db) == expected["db_sha256"], "immutable backup SHA differs")
    actual, head, opens, terms, facts = snapshot(db)
    must(actual == expected["db_sha256"] and len(opens) == len(terms) == 1 and not facts,
         "not one physical no-model replacement with no facts")
    singleton, fmt, scope, log_id, session, generation, base, seal, seq, rev = head
    must(tuple(expected[k] for k in BINDING_KEYS) == (scope, log_id, session, generation, base, seal)
         and singleton == 1 and fmt == FORMAT.decode() and seq == 1 and rev == base + 1,
         "carrier identity or confirmed revision differs")
    prev, opened_id, exec_id, term_id, prev_rev, frame, count, fact_bytes = opens[0]
    must(prev == count == fact_bytes == 0 and prev_rev == base and len({opened_id, exec_id, term_id}) == 3,
         "unexpected opening/predecessor/fact count")
    fixed = FORMAT + b"".join(uid(x) for x in (scope, log_id, session, generation))

    def row_hash(seq, rid, old, new, body):
        return hashlib.sha256(fixed + uid(rid) + b64(base) + seal.encode()
                              + b64(seq) + b64(old) + b64(new) + body).digest()

    must(isinstance(frame, bytes) and 32 < len(frame) <= (32 + MAX_BODY), "invalid opening frame")
    body = frame[32:]
    owner_wire = b"".join(uid(x) for x in (opened_id, exec_id, term_id))
    must(frame[:32] == hashlib.sha256(b"ConversationOwned/v1" + owner_wire
                                      + row_hash(prev, opened_id, prev_rev, 0, body)).digest(),
         "physical open digest differs")
    opening = decode(body)
    must(set(opening) == {"binding", "input", "opened", "version"} and type(opening["version"]) is int
         and opening["version"] == 1 and opening["opened"]["kind"] == "turn_opened",
         "not the original selected open format")
    binding = opening["binding"]
    attrs = binding["attribution"]
    agent = attrs["agent"]
    opened = opening["opened"]["payload"]
    must(set(binding) == {"operation_id", "opened_record_id", "attribution"}
         and binding["opened_record_id"] == opened_id and binding["operation_id"] == term_id
         and attrs["execution_id"] == exec_id and agent["session_id"] == session
         and opened["base_history_revision"] == base and opened["task"]["text"] == expected["input"],
         "opening does not bind the same turn and literal input")
    uid(agent["thread_id"])
    uid(agent["turn_id"])
    ordinal, rid, frame = terms[0]
    must(rid == term_id and ordinal == seq and isinstance(frame, bytes)
         and 48 < len(frame) <= (48 + MAX_BODY) and frame[:16] == b64(base) + b64(rev),
         "physical terminal frame differs")
    body = frame[48:]
    must(frame[16:48] == row_hash(seq, term_id, base, rev, body), "physical terminal digest differs")
    env = decode(body)
    must(set(env) == {"body", "body_sha256"} and env["body_sha256"] == canonical_digest(env["body"])
         and body == canonical_json(env), "V2 term is not exactly the canonical sealed payload")
    terminal = env["body"]
    must(terminal["binding"] == binding and pair(terminal["expected"]) == (prev, base),
         "terminal binding/predecessor differs")
    rows = replacement_fold(terminal, opening, seed, expected)
    return dict(format="pr11v-cold-replacement-v1", independent_checkpointed_image_sha256=actual,
                old_revision=base, new_revision=rev, before_rows=len(seed), after_rows=len(rows),
                unchanged_row_count=True, history_replaced_not_appended=True, context_effect="history_compacted",
                physical_opens=1, physical_terminals=1, physical_facts=0, terminal_body_sha256=env["body_sha256"],
                canonical_history_sha256=canonical_digest(rows), last_history_turn_sha256=canonical_digest(agent["turn_id"]),
                desktop_tested=False, installed_runtime_reopened=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--seed", type=Path, required=True, help="pinned canonical resume state JSON")
    p.add_argument("--expected", type=Path, required=True, help="trusted private synthetic fixture expectations")
    a = p.parse_args()
    seed = decode(a.seed.read_bytes())["conversation"]["messages"]
    expected = decode(a.expected.read_bytes())
    print(json.dumps(verify(a.db, seed, expected), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
