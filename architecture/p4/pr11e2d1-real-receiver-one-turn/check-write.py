#!/usr/bin/env python3
"""E2d1 synthetic coordinator -> one selected turn; no cold reader built into this lane."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sqlite3
import stat
import subprocess
import tempfile
from contextlib import closing

E2C1 = "8d4c7e15649b7eff9e908b59e1c9c3c1915723e6abc3bbe4cf361953f3f2c88f"
E2C1_READER = "b8d2b0560a51752443f7a693d1d2b26ca11c8c76ea05afc2e08d9c8a5e611f99"
E2C1_STOCK = "8cede456d227a9f78550a44cb1d3d31b4c59530916811f5d34c503e46aaa68ce"
AR_WRITER = "a3a3f23388a87adafcfcbfe0e06c8aafb99e5531f62a6cef75c6a1c7bcd39cd5"
AR_REFERENCE = "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"
AR_ORDINARY = "9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199"
T_WRITER = (
    "app_server::http::tests::migrated_text::"
    "actual_cutover_send::actual_cutover_accepts_one_fixture_turn"
)
ACK_FIELDS = ["E2C2_PRODUCTION_COMMIT", "E2D_ACTUAL_CUTOVER_JSON", "E2D_ACTUAL_CUTOVER_SHA256"]
IDS = ("scope", "log_id", "generation", "session_id")
BODY_IDS = ("opened_id", "execution_id", "terminal_operation_id")
SHARED = (*IDS, "base_seal_sha256", "source_cutoff", "canonical_seed_sha256",
          "canonical_history_sha256", "source_journal_file_sha256")
INPUT_FIELDS = set((*SHARED, "version", "seed", "permission", "source_generation",
                    "source_content_sha256", "prepared_receipt_sha256", "owner_selection_sha256",
                    "profile_sha256", "effective_profile_sha256", "role_path", "saved_basename"))
OUTPUT_FIELDS = set((*SHARED, "version", "initial_revision", "final_revision", "final_history_sha256",
                     "last_history_turn", "terminal", "messages", "request_id", "typed_output"))
SEND_TEXT = "ordinary migrated hello"
ANSWER_TEXT = 'Fake final answer. task="ordinary migrated hello"; context_chunks=0; tools=0'
TYPED_OUTPUT = "typed outcome, not context or transcript"
REQUEST_ID = "pr11e2d-actual-first"
FLOOR = 2 << 30
LIMIT = 1 << 20


def need(ok, note):
    if not ok:
        raise RuntimeError(note)


def hash_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned_json(path, limit=LIMIT):
    need(path.resolve(strict=True) == path, "unexpected receipt path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        m = os.fstat(stream.fileno())
        need(stat.S_ISREG(m.st_mode) and m.st_uid == os.getuid() and m.st_nlink == 1
             and (m.st_mode & 0o077) == 0 and 0 < m.st_size <= limit,
             "unexpected receipt file")
        raw = stream.read(limit + 1)
    need(len(raw) == m.st_size, "receipt size changed")
    return raw, json.loads(raw)


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def original_seed(e2, journal, backend, sid):
    raw, size = None, journal.stat().st_size
    need(0 < size <= 64 << 10, "stock fixture journal exceeds source bound")
    if backend == "jsonl":
        raw = journal.read_bytes()
        need(len(raw) == size, "stock JSONL journal changed")
        records = [json.loads(line) for line in raw.splitlines()]
    else:
        # The exact E2d fixture has closed its writer and published the source
        # under a fence. Open only this independently selected tiny stock db.
        with closing(sqlite3.connect(journal.as_uri() + "?mode=ro&immutable=1", uri=True)) as con:
            physical = con.execute("SELECT sequence,payload FROM journal ORDER BY sequence LIMIT 3").fetchall()
        need([seq for seq, _ in physical] == [1,2], "unexpected stock SQLite row sequence")
        records = [json.loads(body) for _,body in physical]
    need(len(records) == 2, "unexpected stock fixture record count")
    messages = []
    for seq, (rec, role, expected_text) in enumerate(zip(records, ("User", "Assistant"),
                                                        ("old input", "done")), 1):
        if backend == "jsonl":
            need(rec["kind"] == "history_mutated" and rec["payload"]["storage"] == "inline",
                 "unexpected stock JSONL record kind")
            payload = rec["payload"]["value"]
        else:
            need(rec["entry"]["kind"] == "history_mutated", "unexpected stock SQLite record kind")
            payload = rec["entry"]["payload"]
        need(rec["session_id"] == sid and rec["session_seq"] == seq and rec["turn_id"] is None
             and payload["previous_revision"] == seq - 1 and payload["new_revision"] == seq
             and len(payload["messages"]) == 1, "unexpected source revision or identity")
        item = payload["messages"][0]
        need(item["role"] == role and e2["nonnil_uuid"](item["id"]) and len(item["parts"]) == 1
             and item["parts"][0]["payload"] == {"Text":{"text":expected_text}},
             "unexpected synthetic source entry")
        messages.append(item)
    need(messages[0]["id"] != messages[1]["id"], "duplicate original message identity")
    return dict(conversation=dict(messages=messages, model_context=[],
                                  revision=dict(session_seq=2,history_revision=2)),
                usage=dict(session_id=sid,revision=0,latest_turn_id=None,requests=[]),
                last_history_turn=None,interrupted_turns=[])


def read_cutover(c, h, e2, base, native, backend):
    pin_cwd, pin_env = h["env_of"](base, "fingerprint")
    produce_cwd, produce_env = h["env_of"](base, "produce")
    e2b_worker_cwd = h["mkdir"](base / "matched-worker")
    expected_receiver = h["mkdir"](Path(produce_env["TMPDIR"]) / "e2d-receiver")
    profile = c["profile_bytes"](native["stock"], e2b_worker_cwd, backend, "flat")
    profile_path = pin_cwd / "synthetic-profile.json"
    write_new(profile_path, profile.encode())
    pin_env.update(PROTEUS_E2B_PROFILE_FILE=str(profile_path), PROTEUS_E2C1_PROFILE_SHAPE="flat")
    t_profile = c["T_PROFILE"]
    pin = h["libtest"](native["reader"], t_profile, pin_cwd, pin_env,
                       ["E2B_EFFECTIVE_SHA256"])["E2B_EFFECTIVE_SHA256"]
    need(re.fullmatch(r"[0-9a-f]{64}", pin) and pin != hash_bytes(profile.encode()),
         "invalid independently loaded profile pin")
    receipts = []

    def libtest(exe, test, cwd, env, fields):
        need(test == c["T_FIXTURE"] and not receipts, "expected one E2d production invocation")
        report = h["libtest"](exe, test, cwd, dict(env, PROTEUS_E2C2_USE_COORDINATOR="1",
                                                PROTEUS_E2D1_EXPORT="1"), fields + ACK_FIELDS)
        need(report.pop(ACK_FIELDS[0]) == "confirmed", "missing actual production coordinator ACK")
        raw, digest = report.pop(ACK_FIELDS[1]).encode(), report.pop(ACK_FIELDS[2])
        need(0 < len(raw) <= LIMIT and hash_bytes(raw) == digest, "cutover report SHA mismatch")
        receipts.append((raw, digest))
        return report

    case, roots = c["native_fixture"](dict(h, libtest=libtest), e2, native["producer"],
                                      produce_cwd, produce_env, backend, "flat", profile, pin)
    need(len(receipts) == 1 and roots["receiver_root"] == expected_receiver,
         "producer did not use its independently reserved receiver")
    raw, digest = receipts[0]
    receipt = json.loads(raw)
    need(set(receipt) == INPUT_FIELDS and type(receipt["version"]) is int and receipt["version"] == 1
         and receipt["permission"] == "normal" and receipt["role_path"] == [],
         "unexpected cutover receipt fields/profile")
    session, alias = case["retired"]["session"], Path(case["retired"]["session_dir"])
    stock_slot_id = session["session_id"]
    need(receipt["session_id"] == stock_slot_id and receipt["saved_basename"] == alias.name
         and receipt["profile_sha256"] == case["profile_sha256"] and receipt["effective_profile_sha256"] == pin
         and all(e2["nonnil_uuid"](receipt[k]) for k in (*IDS, "source_generation"))
         and len({receipt[k] for k in (*IDS, "source_generation")}) == len(IDS) + 1,
         "cutover was not for the retained stock selection")
    init = dict(backend=backend, config_root=str(roots["config_root"]),
                workspace=str(roots["workspace_path"]), prepared_root=str(roots["prepared_root"]),
                receiver_root=str(expected_receiver), profile=dict(path=case["profile_path"],
                   file_sha256=case["profile_sha256"], effective_sha256=pin, role_path=[], permission="normal"))
    selection = dict(saved_basename=alias.name, expected_session_id=stock_slot_id)
    expected_selection = hash_bytes(e2["canon"]([e2["SELECTION_DOMAIN"],init,selection]))
    control = alias.parent / f".{alias.name}.storage-control.json"
    _, ledger = pinned_json(control)
    owner = ledger["ownership"]
    need(owner["kind"] == "conversation_committed_v1" and owner["donor"] == session
         and receipt["source_generation"] == owner["donor_generation"]
         and receipt["source_content_sha256"] == owner["donor_content_sha256"]
         and receipt["prepared_receipt_sha256"] == owner["receipt_sha256"]
         and owner["receiver_root"] == str(expected_receiver)
         and owner["receiver_scope"] == receipt["scope"] and owner["receiver_log"] == receipt["log_id"]
         and owner["receiver_generation"] == receipt["generation"]
         and owner["receiver_base_sha256"] == receipt["base_seal_sha256"]
         and owner["profile_path"] == case["profile_path"] and owner["profile_sha256"] == receipt["profile_sha256"]
         and owner["effective_profile_sha256"] == pin and owner["role_path"] == []
         and owner["permission"] == "normal" and owner["workspace"] == str(roots["workspace_path"])
         and expected_selection == receipt["owner_selection_sha256"], "owner receipt metadata changed")
    journal = alias / ("journal.jsonl" if backend == "jsonl" else "journal.sqlite")
    need(journal.resolve(strict=True) == journal and journal.is_file()
         and h["file_sha"](journal) == receipt["source_journal_file_sha256"],
         "independent source journal SHA differs")
    seed = original_seed(e2, journal, backend, stock_slot_id)
    need(seed == receipt["seed"] and receipt["source_cutoff"] == owner["donor_revision"] == seed["conversation"]["revision"]
         and owner["receiver_base_revision"] == receipt["source_cutoff"]["history_revision"]
         and hash_bytes(e2["canon"](seed)) == receipt["canonical_seed_sha256"]
         and hash_bytes(e2["canon"](seed["conversation"]["messages"])) == receipt["canonical_history_sha256"]
         and h["file_sha"](journal) == receipt["source_journal_file_sha256"],
         "cutover receipt differs from independent legacy history")
    roots["worker_cwd"] = e2b_worker_cwd
    return case, roots, raw, digest, receipt


def verify_writer(e2, receipt, witness):
    need(set(witness) == OUTPUT_FIELDS and type(witness["version"]) is int and witness["version"] == 1
         and all(receipt[k] == witness[k] for k in SHARED), "writer selected a different cutover")
    h = receipt["source_cutoff"]["history_revision"]
    initial, final = dict(session_seq=0, history_revision=h), dict(session_seq=1, history_revision=h+1)
    need(witness["initial_revision"] == initial and witness["final_revision"] == final and
         witness["request_id"] == REQUEST_ID and witness["typed_output"] == TYPED_OUTPUT and
         e2["nonnil_uuid"](witness["last_history_turn"]), "unexpected confirmed writer revision or outcome")
    rows = witness["messages"]
    prefix = receipt["seed"]["conversation"]["messages"]
    need(len(rows) == len(prefix) + 2 and rows[:-2] == prefix and
         hash_bytes(e2["canon"](rows)) == witness["final_history_sha256"] and
         all(e2["nonnil_uuid"](m["id"]) for m in rows) and len({m["id"] for m in rows}) == len(rows),
         "canonical history prefix/suffix/IDs changed")
    for row, role, expected in zip(rows[-2:], ("User", "Assistant"), (SEND_TEXT, ANSWER_TEXT)):
        need(row["role"] == role and len(row["parts"]) == 1 and
             row["parts"][0]["payload"] == {"Text":{"text":expected}}, "unexpected synthetic turn suffix")
    terminal = witness["terminal"]
    need(set(terminal) == set((*BODY_IDS, "predecessor", "current", "body_sha256", "body", "fact_count")) and
         all(e2["nonnil_uuid"](terminal[k]) for k in BODY_IDS) and len({terminal[k] for k in BODY_IDS}) == 3
         and terminal["predecessor"] == initial and terminal["current"] == final
         and type(terminal["fact_count"]) is int and 0 < terminal["fact_count"] <= 64,
         "unmatched terminal owner or revision")
    raw_body = terminal["body"].encode()
    need(0 < len(raw_body) <= LIMIT and hash_bytes(raw_body) == terminal["body_sha256"],
         "terminal body differs from retained hash")
    envelope = json.loads(raw_body)
    need(set(envelope) == {"body", "body_sha256"}
         and hash_bytes(e2["canon"](envelope["body"])) == envelope["body_sha256"],
         "terminal inner body fails its separate canonical digest")
    body = envelope["body"]
    need(body["expected"] == initial and body["history"]["kind"] == "append" and
         body["history"]["messages"] == rows[-2:] and body["output"]["text"] == TYPED_OUTPUT,
         "terminal body does not attest exactly the selected turn")
    binding = body["binding"]
    attribution = binding["attribution"]
    need(binding["opened_record_id"] == terminal["opened_id"] and
         binding["operation_id"] == terminal["terminal_operation_id"] and
         attribution["execution_id"] == terminal["execution_id"] and
         attribution["agent"]["session_id"] == receipt["session_id"] and
         attribution["agent"]["turn_id"] == witness["last_history_turn"],
         "terminal body attribution differs from independently retained IDs")


def sibling(h, native, case, base, backend, label):
    row = case["sibling"]
    with h["worker"](native["stock"], base, label, backend) as worker:
        response = worker.call("execute", {"operation":"open", "path":row["session_dir"]}).get("result", {})
    need(response.get("result") == "session" and response["descriptor"]["session"] == row["session"],
         "ordinary sibling no longer opens with its exact locator")
    return response["descriptor"]


def ensure_receiver_closed(path):
    need(path.resolve(strict=True) == path, "receiver lock substitution")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        m = os.fstat(stream.fileno())
        need(stat.S_ISREG(m.st_mode) and m.st_nlink == 1, "unmatched receiver lock")
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def run(c, h, e2, base, native, pins, backend):
    case, roots, raw, pin, receipt = read_cutover(c, h, e2, base, native, backend)
    expected_slot = roots["receiver_root"] / receipt["scope"] / receipt["log_id"]
    need(h["owned_dir"](str(expected_slot), roots["receiver_root"]) == expected_slot,
         "exact committed receiver slot missing")
    db = expected_slot / "conversation.sqlite"
    need(db.resolve(strict=True) == db and db.is_file(), "committed receiving genesis missing")
    source_sibling = sibling(h, native, case, base, backend, "sibling-before")
    guard = lambda: {key:c["stat_tree"](h, val) for key,val in roots.items()}
    before = guard()
    locks = c["fixture_locks"](e2, case, roots)
    prior_locks = c["lock_snapshot"](e2, before, locks)
    receiver_lock = next(path for (group, _),path in locks.items() if group == "receiver_root")
    need(receiver_lock == expected_slot.parent / f".{expected_slot.name}.write.lock",
         "receiver lease has unexpected identity")
    artifacts = h["mkdir"](base / "artifacts")
    inp, out = artifacts / "cutover.json", artifacts / "first-turn.json"
    write_new(inp, raw)
    writer_cwd, env = h["env_of"](base, "core-writer")
    env.update(
        PROTEUS_TEST_E2D_WRITER_INPUT=str(inp),
        PROTEUS_TEST_E2D_WRITER_INPUT_SHA256=pin,
        PROTEUS_TEST_E2D_WRITER_RECEIPT=str(out),
        PROTEUS_TEST_E2D_WORKSPACE=str(roots["workspace_path"]),
        PROTEUS_TEST_E2D_RECEIVER_ROOT=str(roots["receiver_root"]),
        PROTEUS_TEST_E2D_ARTIFACT_ROOT=str(base),
        PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER=str(native["conversation"]),
        PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER_SHA256=pins["conversation"],
        PROTEUS_TEST_REFERENCE_MODULE=str(native["reference"]),
        PROTEUS_TEST_REFERENCE_MODULE_SHA256=pins["reference"],
        PROTEUS_TEST_SESSION_STORAGE_MODULE=str(native["ordinary"]),
    )
    h["libtest"](native["core"], T_WRITER, writer_cwd, env, [])
    raw_out, witness = pinned_json(out)
    retained = hash_bytes(raw_out)
    verify_writer(e2, receipt, witness)
    ensure_receiver_closed(receiver_lock)
    after_writer = guard()
    need(sibling(h, native, case, base, backend, "sibling-after") == source_sibling,
         "ordinary sibling descriptor changed")
    after_sibling = guard()
    writer_locks = c["lock_snapshot"](e2, after_writer, locks)
    final_locks = c["lock_snapshot"](e2, after_sibling, locks)
    # Compare source, staging, workspace and every original lock inode. The
    # only durable changes allowed outside test artifacts are the exact
    # committed receiver database and its own allowed SQLite sidecars.
    carrier = {str((expected_slot / name).relative_to(roots["receiver_root"]))
               for name in ("conversation.sqlite", "conversation.sqlite-wal", "conversation.sqlite-shm")}
    need(any(before["receiver_root"].get(k) != after_writer["receiver_root"].get(k) for k in carrier),
         "one-turn writer did not advance its physical receiving carrier")

    def without_carrier(tree):
        clean = {group:dict(items) for group, items in tree.items()}
        for key in carrier:
            if key in clean["receiver_root"]:
                need(clean["receiver_root"][key] is not None, "SQLite file replaced by directory")
                del clean["receiver_root"][key]
        return clean

    # The sibling Open may update its own PID text; compare it separately,
    # never normalizing source bytes or permitting a stock PID edit by writer.
    only_sibling = next(key for key, path in locks.items()
                        if key[0] == "config_root" and
                        path.name == f'.{Path(case["sibling"]["session_dir"]).name}.write.lock')
    need(all(prior_locks[k][0] == writer_locks[k][0] == final_locks[k][0] for k in locks),
         "guarded lock was replaced")
    need(all(prior_locks[k] == writer_locks[k] for k in locks if k[0] == "config_root") and
         all(writer_locks[k] == final_locks[k] for k in locks if k != only_sibling),
         "unexpected lock PID change outside its own phase")
    normalized_writer = without_carrier(after_writer)
    # Existing inode/type/PID syntax verified by lock_snapshot above.
    for group, label in locks:
        normalized_writer[group][label] = before[group][label]
    need(normalized_writer == without_carrier(before), "writer changed data outside the receiver")
    after_sibling["config_root"][only_sibling[1]] = after_writer["config_root"][only_sibling[1]]
    need(after_sibling == after_writer, "ordinary sibling Open changed durable inventory")
    need(hash_bytes(pinned_json(inp)[0]) == pin and hash_bytes(pinned_json(out)[0]) == retained,
         "case receipts changed after validation")
    return dict(
        backend=backend, result="write-confirmed", coordinator_acks=1, writer_tests=1,
        writer_receipt=str(out), writer_receipt_sha256=retained,
        cutover=str(inp), cutover_sha256=pin,
        receiver_root=str(roots["receiver_root"]), receiver_database=str(db),
        canonical_history_sha256=witness["final_history_sha256"],
        actual_receiver=True, receiver_lease_released=True, source_unchanged=True,
        ordinary_sibling_unchanged=True, cold_tested=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("e2c1-controller", "e0b-controller", "e2a-controller", "core-elf",
                  "producer-elf", "reader-elf", "stock-elf", "conversation-elf", "reference-elf",
                  "ordinary-elf", "native-lock", "output-parent"):
        parser.add_argument("--" + field, type=Path, required=True)
    for field in ("core-sha256", "producer-sha256"):
        parser.add_argument("--" + field, required=True)
    parser.add_argument("--backend", choices=("jsonl","sqlite"), action="append", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    path = args.e2c1_controller.resolve(strict=True)
    need(hash_bytes(path.read_bytes()) == E2C1, "wrong E2c1 controller")
    c = runpy.run_path(str(path))
    h = c["load_helper"](args.e0b_controller, c["E0B"])
    e2 = c["load_helper"](args.e2a_controller, c["E2A"])
    pins = dict(core=args.core_sha256, producer=args.producer_sha256,
                reader=E2C1_READER, stock=E2C1_STOCK,
                conversation=AR_WRITER, reference=AR_REFERENCE, ordinary=AR_ORDINARY)
    native = {k:h["elf"](getattr(args,k+"_elf"),v) for k,v in pins.items()}
    need(len(set(native.values())) == len(native), "native roles are not independently pinned")
    parent = args.output_parent.resolve(strict=True)
    m = parent.stat()
    need(parent.is_dir() and m.st_uid == os.getuid() and not (m.st_mode & 0o077),
         "output parent must be an owned private stand directory")
    need(len(set(args.backend)) == len(args.backend), "duplicate backend selection")
    lock_path = args.native_lock.resolve(strict=True)
    def space_floor():
        need(all(shutil.disk_usage(p).free >= FLOOR for p in (parent, lock_path.parent)),
             "stand below 2 GiB floor")
    with lock_path.open("rb") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        space_floor()
        base = Path(tempfile.mkdtemp(dir=parent, prefix="e2d1-"))
        results = []
        for backend in args.backend:
            space_floor()
            results.append(run(c,h,e2,h["mkdir"](base / backend),native,pins,backend))
        for k, p in native.items():
            h["elf"](p, pins[k])
        data = dict(scope="synthetic-e2d1-actual-cutover-single-turn", result="write-confirmed",
                    cases=results, pins=pins, cold_tested=False, ordinary_product_route=False)
        report = base / "verified-writes.json"
        write_new(report, (json.dumps(data, sort_keys=True) + "\n").encode())
        print(json.dumps(dict(**data, controller_report=str(report),
                              controller_report_sha256=h["file_sha"](report)), sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        raise SystemExit("E2d1 controller failed: " + (str(exc) if type(exc) is RuntimeError else type(exc).__name__))
