#!/usr/bin/env python3
"""PR11y read-only comparator for a single ordinary test Turn after V2 Replace.

The previously verified fixture and independently pinned stock seed are the
expected prefix. Read closed SQLite only. Never launch an agent, edit a file,
execute a tool or treat a claimed projection in the new receipt as expectation.
"""
import hashlib
import re

from compare_projection import COMPACTED, exact_row
from compare_reopen import expected_snapshot, no_sidecars
from loopback_probe import must
from verify_committed_http_db import FIVE, FORMAT, FRAME_MAX, b64, canonical_json, decode, file_sha, pair, uid
from verify_restart_chain import snapshot
from verify_usage_provenance import canonical_sha

INPUT = "Что дальше? 🧭"
ANSWER = "Проверено 🧪"
OUTPUT = "typed outcome, not context or transcript"


def read_private(path, limit=65536):
    must(path == path.resolve(strict=True) and path.is_file(), "expected a private ordinary fixture file")
    with path.open("rb") as fp:
        raw = fp.read(limit + 1)
    must(len(raw) <= limit, "private fixture artifact bound exceeded")
    return decode(raw)


def decode_append(head, opening_row, terms_row, facts, old_owner):
    _, _, scope, log_id, session, generation, base, seal, seq, rev = head
    prev, opened, execution, terminal, prev_rev, frame, count, total = opening_row
    must((prev, prev_rev, seq, rev) == (1, 3, 2, 4) and count == len(facts) == 5
         and total == sum(len(f[3]) for f in facts), "wrong next open boundary or fact budget")
    ids = (opened, execution, terminal)
    seen = set(old_owner)
    must(len(set(ids)) == 3 and seen.isdisjoint(ids), "next turn reused an old owner")
    seen.update(ids)
    fixed = FORMAT + b"".join(uid(v) for v in (scope, log_id, session, generation))
    owner_wire = b"".join(uid(v) for v in ids)

    def row_digest(position, rid, old, new, data):
        return hashlib.sha256(fixed + uid(rid) + b64(base) + seal.encode()
                              + b64(position) + b64(old) + b64(new) + data).digest()

    def owned(blob, ordinal, rid):
        must(isinstance(blob, bytes) and 32 < len(blob) <= FRAME_MAX, "wrong owned frame size")
        payload = blob[32:]
        must(blob[:32] == hashlib.sha256(b"ConversationOwned/v1" + owner_wire
                                         + row_digest(prev, rid, prev_rev, ordinal, payload)).digest(),
             "owned open/fact physical digest mismatch")
        return decode(payload)

    opened_body = owned(frame, 0, opened)
    binding = opened_body["binding"]
    attr = binding["attribution"]
    turn = attr["agent"]["turn_id"]
    uid(turn)
    uid(attr["agent"]["thread_id"])
    opened_payload = opened_body["opened"]["payload"]
    must(set(opened_body) == {"version", "binding", "input", "opened"} and
         type(opened_body["version"]) is int and opened_body["version"] == 1 and
         opened_body["opened"]["kind"] == "turn_opened" and opened_payload["base_history_revision"] == prev_rev and
         binding["operation_id"] == terminal and binding["opened_record_id"] == opened and
         attr["execution_id"] == execution and attr["agent"]["session_id"] == session and
         opened_payload["task"]["text"] == INPUT, "next typed opening does not bind exact input/session")
    user = opened_body["input"]
    exact_row(user, "User", "user", INPUT)
    ordered = []
    payloads = {}
    for n, (rid, parent, ordinal, packed) in enumerate(facts, 1):
        must(parent == prev and ordinal == n and rid not in seen, "fact owner/order/ID differs")
        seen.add(rid)
        decoded = owned(packed, ordinal, rid)
        if decoded["kind"] == "checkpoint":
            must(set(decoded) == {"kind", "messages"}, "unsupported checkpoint")
            kind, payload = "checkpoint", decoded["messages"]
        else:
            must(set(decoded) == {"kind", "entry"} and decoded["kind"] == "journal"
                 and set(decoded["entry"]) == {"kind", "payload"}, "not a closed journal fact")
            kind, payload = decoded["entry"]["kind"], decoded["entry"]["payload"]
        must(kind not in payloads, "duplicate ordered fact")
        ordered.append(kind)
        payloads[kind] = payload
    must(ordered == FIVE, "wrong normal no-tool unary flight")
    context_request = payloads["context_request_recorded"]
    context_response = payloads["context_response_recorded"]
    uid(context_request["invocation_id"])
    must(context_request["invocation_id"] == context_response["invocation_id"] and
         context_request["task"]["text"] == INPUT and context_response["outcome"]["status"] == "success",
         "different or unsuccessful context operation")
    request = payloads["model_request_recorded"]
    response = payloads["model_response_recorded"]
    uid(request["exchange_id"])
    must(request["exchange_id"] == response["exchange_id"] and request["origin"] == "direct" and
         request["owner"] == {"owner": "workflow"} and response["outcome"]["status"] == "response",
         "provider response not bound to the same workflow request")
    reply = response["outcome"]["response"]
    must(reply["tool_calls"] == [] and reply["usage"] is None and reply["finish_reason"] == "Stop"
         and reply["messages"] == payloads["checkpoint"] and len(reply["messages"]) == 1,
         "expected one answered model row, no tools and unknown usage")
    assistant = reply["messages"][0]
    exact_row(assistant, "Assistant", "model", ANSWER)

    ordinal, rid, payload = terms_row
    must(ordinal == seq and rid == terminal and isinstance(payload, bytes) and 48 < len(payload) <= FRAME_MAX
         and payload[:16] == b64(prev_rev) + b64(rev), "wrong next terminal physical row")
    raw = payload[48:]
    must(payload[16:48] == row_digest(seq, rid, prev_rev, rev, raw), "wrong next terminal frame digest")
    env = decode(raw)
    t = env["body"]
    must(set(env) == {"body", "body_sha256"} and env["body_sha256"] == canonical_sha(t) and
         raw == canonical_json(env) and set(t) == {"version", "binding", "expected", "history", "output"} and
         type(t["version"]) is int and t["version"] == 1 and t["binding"] == binding and
         set(t["expected"]) == {"session_seq", "history_revision"} and pair(t["expected"]) == (prev, prev_rev) and
         t["history"] == {"kind": "append", "messages": [user, assistant]} and
         t["output"] == {"text": OUTPUT, "metadata": {"secret": "[REDACTED]"}},
         "next terminal not the exact V1 append and redacted typed outcome")
    return turn, request["exchange_id"], request["request"], user, assistant


def compare_next(cold, seed, expected, cold_receipt, appended_db, fresh_request_receipt, capture):
    before = expected_snapshot(cold, seed, expected, cold_receipt)
    must(not cold.samefile(appended_db), "run must use a separate checkpointed work copy")
    no_sidecars(cold)
    no_sidecars(appended_db)
    prior_sha, prior_head, prior_open, prior_term, prior_facts = snapshot(cold)
    db_sha, head, opens, terms, facts = snapshot(appended_db)
    must(prior_sha == expected["db_sha256"] and prior_head[:-2] == head[:-2] and prior_head[-2:] == (1, 3) and
         head[-2:] == (2, 4) and len(opens) == len(terms) == 2 and not prior_facts and
         opens[:1] == prior_open and terms[:1] == prior_term,
         "prior physical V2 owner or exact terminal bytes changed")
    prior = decode(prior_term[0][2][48:])["body"]
    prefix = prior["history"]["messages"]
    must(canonical_sha(prefix) == before["canonical_history_sha256"], "old canonical replacement prefix differs")
    turn, exchange, request, user, assistant = decode_append(head, opens[1], terms[1], facts, prior_open[0][1:4])
    prior_turn = prior["binding"]["attribution"]["agent"]["turn_id"]
    must(turn not in (prior_turn, seed["last_history_turn"]) and
         exchange not in {p["exchange_id"] for p in seed["usage"]["requests"]},
         "next model exchange or turn reused old provenance")
    wanted_input = prefix + [user]
    final_history = wanted_input + [assistant]
    present = [v for m in final_history for v in [m["id"], *(p["part_id"] for p in m["parts"])]]
    removed = {v for m in seed["conversation"]["messages"] for v in [m["id"], *(p["part_id"] for p in m["parts"])]}
    must(len(set(present)) == len(present) == 8 and removed.isdisjoint(present),
         "old conversation IDs leaked or an admitted ID was copied")
    must(request["messages"] == wanted_input and request["tools"] == [] and
         request["model"] == {"provider": "fake", "model": "fake-tool-model"},
         "durable canonical model request differs from replacement prefix + fresh input")
    actual_capture = read_private(capture)
    must(actual_capture == {
        "model_request_messages": wanted_input,
        "workflow_input_messages": wanted_input,
        "workflow_model_context": [COMPACTED],
    }, "actual Workflow or model input differs from independently recovered expected input")
    wanted_receipt = {
        "model_request_messages_sha256": canonical_sha(wanted_input),
        "workflow_input_messages_sha256": canonical_sha(wanted_input),
        "workflow_model_context_sha256": canonical_sha([COMPACTED]),
        "fresh_input_sha256": canonical_sha(INPUT),
        "final_history_sha256": canonical_sha(final_history),
        "final_model_context_sha256": canonical_sha([COMPACTED]),
        "last_history_turn_sha256": canonical_sha(turn),
        "history_revision": 4,
        "session_seq": 2,
    }
    got = read_private(fresh_request_receipt, 2048)
    must(isinstance(got, dict) and set(got) == set(wanted_receipt) and
         all(type(got[k]) is int for k in ("session_seq", "history_revision")) and
         all(isinstance(got[k], str) and re.fullmatch("[0-9a-f]{64}", got[k])
             for k in wanted_receipt if k.endswith("_sha256")) and got == wanted_receipt,
         "native report differs from independently verified physical and captured result")
    no_sidecars(cold)
    no_sidecars(appended_db)
    must(file_sha(cold) == prior_sha and file_sha(appended_db) == db_sha,
         "independent pass modified a closed artifact")
    return dict(format="pr11y-workflow-and-model-vs-independent-physical-v1",
                exact_model_and_workflow_input_rows=3, exact_final_history_rows=4,
                old_replacement_open_and_terminal_byte_identical=True,
                workflow_model_context_exact_compaction_marker=True,
                captured_model_matches_durable_request=True, exact_fresh_unicode_identity=True,
                assistant_checkpoint_and_typed_output_verified=True, durable_append_revisions=[3, 4],
                physical_sequence=[1, 2], one_model_exchange=True, five_ordered_facts=True,
                test_model_only=True, fixture_copies_unchanged_by_oracle=True)
