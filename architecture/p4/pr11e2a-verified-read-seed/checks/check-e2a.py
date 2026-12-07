#!/usr/bin/env python3
"""Read a synthetic committed seed over actual matched-worker IPC; no Core/CLI/HTTP or chat."""
import argparse
from contextlib import closing, contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from uuid import UUID

CONTROLLER = "8bc0ffcc43cd0ec5d23ca7f334bf8e82b6dc553ca4281abf559551f826c9e09b"
FIXTURE = "4a856b03faee87c296fe1fbb667bab3ac6f0a10063a9bcad7d452ec102d169b0"
OLD_WORKER = "57f6aa44cf0f4ee2c0ffc6cc0dbcd02376f710cb5e78ffa85cba2913055ece9a"
SEED_SLOT = "stock_owner_seed_private"
SEED_METHOD = SEED_SLOT + ".read_seed"
SELECTION_DOMAIN = "proteus.private.stock-read-seed-selection/v1"
FLOOR = 2 << 30
TEXT = "synthetic legacy history"


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def nonnil_uuid(s):
    u = UUID(s)
    return u.int != 0 and str(u) == s


def stock_message(slot, sid, backend):
    # Independent oracle, not the prepared resume or a reply from the candidate.
    # Only this disposable fixture is read, after the stock producer has exited.
    if backend == "jsonl":
        lines = (slot / "journal.jsonl").read_bytes().splitlines()
        check(len(lines) == 1, "expected one stock row")
        rec = json.loads(lines[0])
        check(rec["kind"] == "history_mutated" and rec["payload"]["storage"] == "inline",
              "unexpected stock JSONL record")
        data = rec["payload"]["value"]
    elif backend == "sqlite":
        db = slot / "journal.sqlite"
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1", uri=True)) as conn:
            rows = conn.execute("SELECT sequence,payload FROM journal ORDER BY sequence LIMIT 2").fetchall()
        check(len(rows) == 1 and rows[0][0] == 1, "expected one SQLite donor row")
        rec = json.loads(rows[0][1])
        check(rec["entry"]["kind"] == "history_mutated", "unexpected stock SQLite record")
        data = rec["entry"]["payload"]
    else:
        raise ValueError("unsupported test backend")
    check(rec["session_id"] == sid and rec["session_seq"] == 1 and rec["turn_id"] is None
          and data["previous_revision"] == 0 and data["new_revision"] == 1
          and len(data["messages"]) == 1, "unexpected fixture record identity/revision")
    msg = data["messages"][0]
    check(nonnil_uuid(msg["id"]) and msg["role"] == "User" and len(msg["parts"]) == 1,
          "unexpected canonical message")
    part = msg["parts"][0]
    check(nonnil_uuid(part["part_id"]) and part["provenance"] == "user"
          and part["scope"] == "conversation" and part["payload"] == {"Text":{"text":TEXT}},
          "missing known fixture message")
    return msg


def oracle(retired, backend, init, req):
    slot, sid = Path(retired["session_dir"]), retired["session"]["session_id"]
    seal = json.loads((slot.parent / ("."+slot.name+".storage-control.json")).read_bytes())["ownership"]
    source = {"session_seq":1, "history_revision":1}
    check(seal["kind"] == "conversation_committed_v1" and seal["donor"] == retired["session"]
          and seal["donor_revision"] == source and seal["receiver_base_revision"] == 1,
          "unexpected pin in independent stock ledger")
    binding = dict(scope=seal["receiver_scope"], log_id=seal["receiver_log"],
                   session_id=sid, incarnation=seal["receiver_generation"])
    check(all(nonnil_uuid(v) for v in binding.values()) and len(set(binding.values())) == 4,
          "invalid fixture receiver identity")
    messages = [stock_message(slot, sid, backend)]
    seed = dict(conversation=dict(messages=messages, model_context=[], revision=source),
                usage=dict(session_id=sid, revision=0, latest_turn_id=None, requests=[]),
                last_history_turn=None, interrupted_turns=[])
    return dict(binding=binding, source_cutoff=source, base_seal_sha256=seal["receiver_base_sha256"],
                owner_selection_sha256=digest(canon([SELECTION_DOMAIN, init, req])),
                canonical_seed_sha256=digest(canon(seed)), seed=seed)


@contextmanager
def seed_process(h, exe, lane, label, init):
    cwd, env = h["env_of"](lane, label)
    env[h["ENV"]] = "owner-read-seed-v1"
    with subprocess.Popen([exe], cwd=cwd, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0) as child:
        try:
            client = h["Client"](child, SEED_SLOT, "stock")
            client.init("v1", init)
            yield client
            child.stdin.close()
            check(child.wait(timeout=10) == 0 and child.stdout.read(1) == b"", "unclean seed-worker exit")
        finally:
            if child.poll() is None:
                child.kill()


def denied(client, request, reason):
    reply = client.call(SEED_METHOD, request)
    check("result" not in reply and reply.get("error", {}).get("code") == -32000
          and reason in reply["error"].get("message", ""), "seed request did not fail at expected check")


def run(h, base, fixture, exe, backend):
    lane = h["mkdir"](base / backend)
    cwd, env = h["env_of"](lane, "producer")
    case = h["fixture"](fixture, cwd, env, backend)
    rows = {k:case[k] for k in ("retired", "sibling")}
    before = {k:h["session_guard"](r) for k,r in rows.items()}
    req = {k:h["saved"](r, r["session"]["session_id"]) for k,r in rows.items()}
    profile = dict(path=case["profile_path"], file_sha256=digest(h["PROFILE"]),
                   effective_sha256=digest(h["EFFECTIVE_PREIMAGE"]), role_path=h["ROLES"], permission="normal")
    init = dict(backend=backend, workspace=case["workspace_path"], profile=profile,
                **{k:case[k] for k in ("config_root","prepared_root","receiver_root")})
    expected = oracle(rows["retired"], backend, init, req["retired"])
    with h["worker"](exe, lane, "observe", backend, init) as c:
        for k, state in (("sibling","legacy_exact"), ("retired","committed_genesis")):
            check(all(c.call(h["METHOD"], query).get("result") == state
                      for query in ({"session":rows[k]["session"]}, req[k], h["saved"](rows[k]))),
                  "existing private observation changed")
    for label in ("seed", "reopened"):
        with seed_process(h, exe, lane, label, init) as c:
            reply = c.call(SEED_METHOD, req["retired"])
            # Canonical comparison also distinguishes true from 1 in nested objects.
            check("result" in reply and canon(reply["result"]) == canon(expected),
                  "seed or bound metadata differs from independent donor oracle")
            if label == "seed":
                denied(c, req["sibling"], "seed read requires a committed receiver")
                denied(c, dict(req["retired"], expected_session_id=req["sibling"]["expected_session_id"]),
                       "saved session id differs from physical slot")
    wrong = dict(init, profile=dict(profile, effective_sha256=digest(b"fixture: alternate selected configuration")))
    with seed_process(h, exe, lane, "other-profile", wrong) as c:
        denied(c, req["retired"], "owner does not match effective selected profile, roles or mode")
    with h["worker"](exe, lane, "stock", backend) as c:
        result = c.call("execute", {"operation":"open","path":rows["sibling"]["session_dir"]}).get("result", {})
        check(result.get("result") == "session" and result["descriptor"]["session"] == rows["sibling"]["session"],
              "ordinary sibling open changed")
    check(before == {k:h["session_guard"](r) for k,r in rows.items()}, "stock donor or ledger changed")
    return dict(independent_full_seed_and_binding_matches=2, includes_fresh_process=True,
                observation_controls=6, legacy_uuid_profile_refusals=3,
                public_stock_sibling_open=True, stock_donor_and_control_unchanged=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("e0b-controller", "fixture-elf", "worker-elf", "native-lock"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--worker-sha256", required=True)
    a = parser.parse_args()
    os.umask(0o077)
    helper = a.e0b_controller.resolve(strict=True)
    check(digest(helper.read_bytes()) == CONTROLLER, "reference controller hash mismatch")
    h = runpy.run_path(str(helper))
    check(a.worker_sha256 not in (OLD_WORKER, FIXTURE), "requires new matched E2a binary")
    fix, exe = h["elf"](a.fixture_elf, FIXTURE), h["elf"](a.worker_elf, a.worker_sha256)
    check(fix != exe, "native targets must differ")
    with a.native_lock.resolve(strict=True).open("rb") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        def reserve():
            check(all(shutil.disk_usage(p).free >= FLOOR for p in
                      (tempfile.gettempdir(), a.native_lock.resolve().parent)), "stand below 2 GiB floor")
        reserve()
        with tempfile.TemporaryDirectory(prefix="proteus-e2a-") as tmp:
            results = {}
            for backend in ("jsonl","sqlite"):
                reserve()
                results[backend] = run(h, Path(tmp).resolve(), fix, exe, backend)
                reserve()
        h["elf"](fix,FIXTURE)
        h["elf"](exe,a.worker_sha256)
    print(json.dumps(dict(scope="private-matched-storage-worker-only", result="passed", backends=results,
                          native_sha256=dict(worker=a.worker_sha256,fixture=FIXTURE),
                          ordinary_cli_or_desktop_started=False, writer_continuation_tested=False),sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError,KeyError,IndexError,ValueError,TypeError,OSError,subprocess.SubprocessError,sqlite3.Error) as e:
        # Avoid including test machine paths, slot keys or raw child output in public logs.
        print("E2a check failed:",str(e) if type(e) is RuntimeError else type(e).__name__,file=sys.stderr)
        sys.exit(1)
