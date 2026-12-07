"""Two native /send calls in one installed-shaped synthetic Core/worker session."""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import time
from urllib.parse import urlencode
from uuid import UUID

W = Path(__file__).resolve().parent.parent
UP = W / "pr11e2e59-release-proof/upgrade.py"
UP_SHA = "2cff07319ea288af241fb07ec854eebb4f7ac5e719f75d06ca382c419153ec78"
WORKER = "proteus-session-storage-module"
WORKER62_TREE = "eeeded981275d825c8afc474b5c9e62726fcf26e"
WORKER62_SHA = "f8f1c00d8705232609dc3d4a1be326e5071bed5b41e097acc039bd220e82e320"
FLOOR = 2 << 30


def load():
    with UP.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != UP_SHA:
            raise RuntimeError("installed synthetic setup source changed")
    spec = importlib.util.spec_from_file_location("upgrade", UP)
    up = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(up)
    return up


def build(up, pin, kind, expected_tree):
    require = up.require
    info = json.loads(pin.read_text())
    require(len(expected_tree) == 40 and all(c in "0123456789abcdef" for c in expected_tree)
            and info["tree"] == expected_tree and info["binary"] == kind
            and Path(info["path"]).name == kind and info["profile"]["test"] is False
            and ("private-installed-e2d56" if kind == "proteus" else "private-installed-fixture")
                in info["features"]
            and isinstance(info["bytes"], int) and 0 < info["bytes"] < (1 << 29)
            and len(info["sha256"]) == 64, "build receipt or exact tree mismatch")
    return info


def install(up, info, archive, dest):
    if archive is None:
        source = Path(info["path"])
        up.require(source.resolve(strict=True) == source and source.is_file()
                   and not source.is_symlink(), "untrusted exact binary path")
        shutil.copy2(source, dest)
    else:
        # No extra full ELF copy on disk, and do not grow past the pinned size.
        with tempfile.TemporaryFile() as err, dest.open("xb") as out:
            child = subprocess.Popen(
                ["/usr/bin/zstd", "-qdc", "--", str(archive.resolve(strict=True))],
                stdout=subprocess.PIPE, stderr=err)
            try:
                total = 0
                while chunk := child.stdout.read(1 << 20):
                    total += len(chunk)
                    up.require(total <= info["bytes"], "archive exceeds exact receipt")
                    out.write(chunk)
                up.require(child.wait(timeout=10) == 0, "exact archive could not be read")
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait()
                child.stdout.close()
    up.require(dest.stat().st_size == info["bytes"] and up.sha(dest) == info["sha256"],
               "physical release binary did not match receipt")
    dest.chmod(0o700)


def leaf_for(runtime, group):
    work, cfg, _, slot, _ = group
    key = bytearray(b"proteus-installed-selection/v1\0")
    for part in (cfg.parent, work, slot.name):
        value = os.fsencode(part)
        key.extend(len(value).to_bytes(8, "little"))
        key.extend(value)
    return runtime / "state/session-cutover-v1" / hashlib.sha256(key).hexdigest()


@contextlib.contextmanager
def accept(up, release, group, mode, phase):
    work, cfg, env, slot, sid = group
    isolated = dict(env, PATH=f"{release}/bin:/usr/bin:/bin")
    cmd, e, token = up.prior.live_http(release / "proteus", cfg, work, isolated, slot, sid, mode)
    s = up.s
    workers = set()
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        child = subprocess.Popen(cmd, cwd=work, env=e, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        try:
            until = time.monotonic() + 20
            while (port := s["ready_port"](s["capture"](out))) is None:
                up.require(child.poll() is None and time.monotonic() < until,
                           "no selected fixture ready: " +
                           s["capture"](err)[-1400:].replace(token, "<test token>"))
                time.sleep(0.02)
            up.require(f"e2d56-fixture admitted {phase}" in s["capture"](err).splitlines(),
                       "wrong installed fixture route")
            workers = up.h.pair(child, release)
            yield port, token, child, workers
        finally:
            s["reap_on_error"](child)
            up.d.reap_descendants()
            up.r.reaped(child.pid, *workers)


def send(up, port, token, path, payload, error=None):
    # Installed fixture protocol for valid scoped requests returns HTTP 200
    # even on command rejection; the body, not the status, distinguishes it.
    result = up.s["request"](port, token, path, payload)
    if error is None:
        up.require(result.get("ok") is True, "valid selected send was refused: " +
                   str(result.get("error"))[:400])
    else:
        up.require(result.get("ok") is False and error in str(result.get("error", "")),
                   "expected exact rejection category: " + error)
    return result


@contextlib.contextmanager
def read_db(path):
    # Not immutable=1: the genuine writer may use WAL while hot. Query from
    # a distinct process/address space and one read-only SQLite snapshot.
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        yield db


def verify_receipt(up, terminal, head, opens, records):
    require = up.require
    fmt, scope, log, sid, generation, base, seal, _, _ = head
    seq = terminal["current"]["session_seq"]
    require(1 <= seq <= len(records), "durable terminal is outside receiver journal")
    num, terminal_id, raw = records[seq - 1]
    previous, current = int.from_bytes(raw[:8], "big"), int.from_bytes(raw[8:16], "big")
    stored, body = raw[16:48], raw[48:]
    material = (fmt.encode("ascii")
                + b"".join(UUID(x).bytes for x in (scope, log, sid, generation, terminal_id))
                + base.to_bytes(8, "big") + seal.encode("ascii")
                + b"".join(x.to_bytes(8, "big") for x in (num, previous, current)) + body)
    prev_seq, opened, execution, open_terminal, prev_rev, _ = opens[seq - 1]
    require(num == seq and prev_seq == seq - 1 and previous == prev_rev == base + seq - 1
            and current == base + seq
            and terminal["predecessor"] == {"session_seq": prev_seq, "history_revision": previous}
            and terminal["current"] == {"session_seq": num, "history_revision": current}
            and terminal["owner"] == {"opened_id": opened, "execution_id": execution,
                                       "terminal_operation_id": terminal_id}
            and open_terminal == terminal_id and hashlib.sha256(material).digest() == stored
            and terminal["record_sha256"] == stored.hex()
            and terminal["body_sha256"] == hashlib.sha256(body).hexdigest(),
            "Control receipt differs from the independent physical row/owner")


def durable(up, control, receiver, sid, seq):
    require = up.require
    raw_control = control.read_bytes()
    log = json.loads(raw_control)
    require(log["deleted"] is False, "stock slot marked deleted")
    owner = log["ownership"]
    v2 = owner["kind"] == "conversation_committed_v2"
    require((v2 and seq == 1) or owner["kind"] == "conversation_committed_v3",
            "expected exact anchored/progress owner, not ordinary")
    anchor = owner if v2 else owner["anchor"]
    bound = anchor["owner"]
    require(Path(bound["receiver_root"]) == receiver
            and bound["donor"]["session_id"] == sid and "pending" not in owner,
            "wrong receiving root, donor, or unfinished terminal")
    dbfile = receiver / bound["receiver_scope"] / bound["receiver_log"] / "conversation.sqlite"
    require(dbfile.resolve(strict=True) == dbfile and dbfile.is_file(), "wrong receiver journal")
    with read_db(dbfile) as db:
        head, = db.execute(
            "SELECT format,scope,log_id,session_id,generation,base_history_revision,"
            "base_seal_sha256,sequence,history_revision FROM conversation_head").fetchall()
        records = db.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
        opens = db.execute("SELECT previous_seq,opened_id,execution_id,terminal_id,previous_rev,"
                           "fact_count FROM conversation_open ORDER BY previous_seq").fetchall()
        facts = db.execute("SELECT open_seq,ordinal,fact_id,payload FROM conversation_fact "
                           "ORDER BY open_seq,ordinal").fetchall()
    require(control.read_bytes() == raw_control, "Control moved during physical snapshot")
    base = bound["receiver_base_revision"]
    require(head == ("sqlite-conversation-attempt/v1", bound["receiver_scope"], bound["receiver_log"],
                     sid, bound["receiver_generation"], base, bound["receiver_base_sha256"],
                     seq, base + seq) and len(opens) == len(records) == seq,
            "receiver identity, head, or durable turn counts differ")
    first = anchor["expected_first_terminal"]
    verify_receipt(up, first, head, opens, records)
    current = first if v2 else owner["confirmed"]["terminal"]
    require(current["current"]["session_seq"] == seq, "wrong confirmed terminal")
    verify_receipt(up, current, head, opens, records)
    return current, first, records, opens, facts, raw_control


def run_one(up, root, release, backend, refer):
    req = up.require
    group, (journal, donor_hash), prefix = up.seed(root, release, backend, refer)
    _, cfg, _, slot, sid = group
    state = root / "runtime/state/session-cutover-v1"
    leaf = leaf_for(root / "runtime", group)
    receiver = leaf / "receiver"
    control = slot.with_name(f".{slot.name}.storage-control.json")
    query = "/conversation?" + urlencode({"session_dir": str(slot)})
    profile_meta = {p: up.sha(p) for p in (cfg, slot / "session.json", journal)}
    custody = {p.name for p in state.iterdir()}
    catalog = up.prior.sha_catalog(cfg)
    req(len(prefix) == 4 and profile_meta[journal] == donor_hash and leaf.name in custody,
        "invalid anchored synthetic seed")

    def rows(port, token):
        body = up.s["request"](port, token, query)
        req(body["source"]["session_id"] == sid, "live or cold read opened a different session")
        return body["conversation"]["messages"]

    def body(number):
        return dict(id=f"e2d63-{backend}-{number}", text=f"{backend}-selected-turn-{number}",
                    session_dir=str(slot))

    with accept(up, release, group, "inspect-two-turns", "anchored") as (port, token, child, workers):
        def same_pair():
            req(child.poll() is None and workers == up.h.pair(child, release),
                "native Core or matched storage worker changed under one HTTP session")
        req(rows(port, token) == prefix, "start did not preserve the complete anchored transcript")
        start = durable(up, control, receiver, sid, 1)
        send(up, port, token, "/send", body(1))
        after_first = rows(port, token)
        up.prior.canned_append(prefix, after_first, body(1)["text"])
        same_pair()
        first = durable(up, control, receiver, sid, 2)
        req(first[0]["predecessor"] == start[0]["current"] and first[1] == start[1]
            and first[2][:1] == start[2] and first[3][:1] == start[3], "first live append rewrote prior data")

        send(up, port, token, "/send", body(1), "already handled this request id")
        req(rows(port, token) == after_first and durable(up, control, receiver, sid, 2) == first,
            "immediate duplicate mutated live history or durable state")
        same_pair()

        send(up, port, token, "/send", body(2))
        after_second = rows(port, token)
        up.prior.canned_append(after_first, after_second, body(2)["text"])
        same_pair()
        second = durable(up, control, receiver, sid, 3)
        req(second[0]["predecessor"] == first[0]["current"] and second[1] == first[1]
            and second[2][:2] == first[2] and second[3][:2] == first[3],
            "second live append rewrote prior data")

        send(up, port, token, "/send", body(3), "migrated text fixture must be reopened before another Turn")
        req(rows(port, token) == after_second and durable(up, control, receiver, sid, 3) == second,
            "third unique request mutated live history or durable state")
        same_pair()
        live_pids = {child.pid} | workers

    with accept(up, release, group, "inspect", "progress") as (port, token, child, workers):
        req(not live_pids.intersection({child.pid} | workers),
            "cold proof reused old Core or worker")
        req(rows(port, token) == after_second and durable(up, control, receiver, sid, 3) == second,
            "cold reader did not reopen the same durable terminal and rows")

    req(all(up.sha(p) == value for p, value in profile_meta.items())
        and up.prior.sha_catalog(cfg) == catalog and {p.name for p in state.iterdir()} == custody,
        "stock profile, donor bytes, or session/custody inventory changed")
    return {"backend": backend, "rows": [len(prefix), len(after_first), len(after_second), len(after_second)],
            "receiving_sequence": [1, 2, 3, 3], "history_revision": [
                state[0]["current"]["history_revision"] for state in (start, first, second, second)],
            "durable_terminal_sha256": [x[0]["record_sha256"] for x in (start, first, second)],
            "unchanged_live_pair": True, "fresh_cold_pair": True, "duplicate_refused": True,
            "limit_refused": True, "donor_unchanged": True, "durable_receipts_checked": True}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--disposable-native-two-turns", action="store_true", required=True)
    p.add_argument("--core-receipt", type=Path, required=True)
    p.add_argument("--core-tree", required=True)
    p.add_argument("--core-archive", type=Path)
    p.add_argument("--worker-receipt", type=Path)
    p.add_argument("--worker-tree")
    p.add_argument("--worker-archive", type=Path)
    args = p.parse_args()
    up = load()
    core = build(up, args.core_receipt, "proteus", args.core_tree)
    if args.worker_receipt is None:
        up.require(args.worker_tree is None and args.worker_archive is None,
                   "explicit worker tree/archive requires a worker receipt")
        prior = W / "pr11e2e62-build"
        worker = build(up, prior / "modules.json", WORKER, WORKER62_TREE)
        up.require(worker["sha256"] == WORKER62_SHA, "default E2d62 worker digest changed")
        worker_archive = prior / "modules.elf.zst"
    else:
        up.require(args.worker_tree is not None, "explicit worker receipt requires exact worker tree")
        worker = build(up, args.worker_receipt, WORKER, args.worker_tree)
        worker_archive = args.worker_archive
    ref = up.h.pinned(W, *up.h.REFERENCE)
    up.require(shutil.disk_usage("/tmp").free > FLOOR + (32 << 20) + core["bytes"] + worker["bytes"],
               "insufficient /tmp space above 2 GiB floor")
    mask = os.umask(0o077)
    root = Path("/tmp") / ("proteus-e2d56-" + secrets.token_hex(8))
    try:
        # The synthetic fixture permits only a fresh private direct child of /tmp.
        root.mkdir(mode=0o700)
        try:
            runtime = root / "runtime"
            release = runtime / "releases/20261207T054000Z-1"
            (release / "bin").mkdir(parents=True, mode=0o700)
            (runtime / "state/session-cutover-v1").mkdir(parents=True, mode=0o700)
            (runtime / "current").symlink_to(release.relative_to(runtime))
            install(up, core, args.core_archive, release / "proteus")
            install(up, worker, worker_archive, release / "bin" / WORKER)
            results = [run_one(up, root, release, backend, ref) for backend in ("jsonl", "sqlite")]
            print(json.dumps({"results": results, "core_tree": core["tree"], "core_sha256": core["sha256"],
                              "worker_tree": worker["tree"], "worker_sha256": worker["sha256"],
                              "fixture_only": True, "ordinary_default_changed": False,
                              "installed_sandbox_verified": False}, sort_keys=True))
        finally:
            shutil.rmtree(root)
    finally:
        os.umask(mask)


if __name__ == "__main__":
    main()
