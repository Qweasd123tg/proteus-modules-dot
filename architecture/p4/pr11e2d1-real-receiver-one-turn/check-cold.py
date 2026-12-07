"""Cold confirmation of E2d1 using a logical clone of the exact closed receiver."""
from contextlib import closing
from pathlib import Path
from uuid import UUID
import argparse
import fcntl
import hashlib
import json
import os
import re
import runpy
import shutil
import sqlite3
import stat
import tempfile

E0B = "8bc0ffcc43cd0ec5d23ca7f334bf8e82b6dc553ca4281abf559551f826c9e09b"
TEST = "service::handoff::audit::tests::e2d_cold::cold_confirm_known_e2d_terminal"
MAX = 16 << 20
FLOOR = 2 << 30


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def data(path, max_bytes=MAX):
    need(path.resolve(strict=True) == path, "unmatched path")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as obj:
        s = os.fstat(obj.fileno())
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid()
             and s.st_size <= max_bytes, "not a bounded owned synthetic file")
        b = obj.read(max_bytes + 1)
        need(len(b) == s.st_size, "synthetic file moved during read")
        return b


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_json(path, pin):
    b = data(path, 1 << 20)
    need(sha(b) == pin, "independent receipt digest mismatch")
    return json.loads(b)


def require_inside(root, path):
    need(path.is_absolute() and path.is_relative_to(root)
         and path != root and path.resolve(strict=True) == path, "foreign synthetic path")


def read_logical(conn):
    conn.execute("PRAGMA trusted_schema=OFF")
    conn.execute("PRAGMA query_only=ON")
    need(conn.execute("PRAGMA quick_check").fetchall() == [("ok",)], "invalid SQLite snapshot")
    schema = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
    need(0 < len(schema) <= 64, "unexpected snapshot schema")
    out = {}
    for kind, table, _, _ in schema:
        if kind != "table":
            continue
        need(re.fullmatch(r"[A-Za-z0-9_]+", table) is not None, "unexpected synthetic table")
        rows = conn.execute(f'SELECT * FROM "{table}" LIMIT 4097').fetchall()
        need(len(rows) <= 4096, "too many synthetic snapshot rows")
        out[table] = sorted(rows, key=repr)
    return schema, out


def record_digest(binding, base_rev, base_seal, term):
    h = hashlib.sha256(b"sqlite-conversation-attempt/v1")
    for v in (binding["scope"], binding["log_id"], binding["session_id"], binding["incarnation"],
              term["terminal_operation_id"]):
        h.update(UUID(v).bytes)
    h.update(base_rev.to_bytes(8, "big"))
    h.update(base_seal.encode("ascii"))
    for v in (term["current"]["session_seq"], term["predecessor"]["history_revision"], term["current"]["history_revision"]):
        h.update(v.to_bytes(8, "big"))
    h.update(term["body"].encode())
    return h.hexdigest()


def snapshot(physical, lock, temp, clone_slot, bind, term):
    dirname = physical.parent
    old_names = ("conversation.sqlite", "conversation.sqlite-wal", "conversation.sqlite-shm")
    need(lock.resolve(strict=True) == lock, "unmatched physical lock")
    with os.fdopen(os.open(lock, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as guard:
        m = os.fstat(guard.fileno())
        need(stat.S_ISREG(m.st_mode) and m.st_nlink == 1 and m.st_uid == os.getuid(), "unmatched physical guard")
        fcntl.flock(guard.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        def snapshot_files():
            need({f.name for f in dirname.iterdir()} <= set(old_names), "unexpected receiver path")
            return {n: data(dirname/n) for n in old_names if (dirname/n).exists()}
        before = snapshot_files()
        need(physical.name in before, "closed main receiver unavailable")
        temp.mkdir(mode=0o700)
        clone_slot.mkdir(mode=0o700, parents=True)
        # Copy the complete captured image under the exact receiver guard.
        # Any WAL replay, checkpointing, or normalization touches the copy only.
        for n, b in before.items():
            (temp/n).write_bytes(b)
        copied = temp/physical.name
        normalized = clone_slot/physical.name
        with closing(sqlite3.connect(copied.as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(normalized)) as out:
            expected = read_logical(src)
            src.backup(out)
            need(out.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",), "could not normalize snapshot")
        with closing(sqlite3.connect(normalized.as_uri()+"?mode=ro&immutable=1",uri=True)) as ro:
            seen = read_logical(ro)
            need(seen == expected, "logical rows changed during private normalization")
            rows = ro.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence LIMIT 3").fetchall()
            need(len(rows) == 1 and rows[0][:2] == (term["current"]["session_seq"], term["terminal_operation_id"]),
                 "physical receiver contains extra terminals or another owner")
        final = data(normalized)
        need(final[18:20] == b"\x01\x01" and {f.name for f in clone_slot.iterdir()}=={physical.name},
             "cold fixture is not a closed rollback image")
        need(snapshot_files() == before, "original receiving database changed during read-only verification")
    return normalized, {n:sha(b) for n,b in before.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("e0b-controller","fixture-elf","native-lock","write-report","output-parent"):
        ap.add_argument("--"+name, type=Path, required=True)
    ap.add_argument("--fixture-sha256", required=True)
    ap.add_argument("--write-report-sha256", required=True)
    args = ap.parse_args()
    os.umask(0o077)
    helper = args.e0b_controller.resolve(strict=True)
    need(sha(data(helper)) == E0B, "unexpected check helper")
    h = runpy.run_path(str(helper))
    exe = h["elf"](args.fixture_elf, args.fixture_sha256)
    root = args.output_parent.resolve(strict=True)
    need(root.stat().st_uid == os.getuid() and root.stat().st_mode & 0o077 == 0, "cold root must be private")
    write_report = args.write_report.resolve(strict=True)
    require_inside(root, write_report)
    report = read_json(write_report, args.write_report_sha256)
    need(report["result"]=="write-confirmed" and sorted(c["backend"] for c in report["cases"])==["jsonl","sqlite"],
         "expected both independently verified writer results")
    out = {}
    lock = args.native_lock.resolve(strict=True)
    with lock.open("rb") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix="cold-e2d1-", dir=root) as dd:
            dest = Path(dd)
            for case in report["cases"]:
                need(all(shutil.disk_usage(s).free >= FLOOR for s in (root,lock.parent)), "stand below hard floor")
                inp, turn = Path(case["cutover"]), Path(case["writer_receipt"])
                receiver, physical = Path(case["receiver_root"]), Path(case["receiver_database"])
                for q in (inp,turn,receiver,physical):
                    require_inside(write_report.parent,q)
                original = read_json(inp,case["cutover_sha256"])
                witness = read_json(turn,case["writer_receipt_sha256"])
                term = witness["terminal"]
                binding = dict(scope=original["scope"],log_id=original["log_id"],
                               session_id=original["session_id"],incarnation=original["generation"])
                need(all(witness[k]==original[k] for k in ("scope","log_id","session_id","generation","canonical_seed_sha256")),
                     "cold witness lost cutover binding")
                base_rev, base_seal = original["source_cutoff"]["history_revision"], original["base_seal_sha256"]
                need(physical == receiver/binding["scope"]/binding["log_id"]/"conversation.sqlite"
                     and sha(term["body"].encode()) == term["body_sha256"], "unmatched terminal or receiving coordinate")
                holder = dest/case["backend"]
                holder.mkdir(mode=0o700)
                clone = holder/"receiver"
                slot = clone/binding["scope"]/binding["log_id"]
                db, before = snapshot(physical,physical.parent.parent/f'.{binding["log_id"]}.write.lock',
                                      holder/"captured",slot,binding,term)
                terminal = dict(receipt=dict(owner={k:term[k] for k in ("opened_id","execution_id","terminal_operation_id")},
                                             predecessor=term["predecessor"],current=term["current"],
                                             body_sha256=term["body_sha256"],record_sha256=record_digest(binding,base_rev,base_seal,term)),
                                body=term["body"])
                pin = dict(version=1,receiver_root=str(clone),binding=binding,base_history_revision=base_rev,
                           base_seal_sha256=base_seal,fact_count=term["fact_count"],terminal=terminal,sqlite_sha256=sha(data(db)))
                raw = json.dumps(pin,separators=(",", ":")).encode()
                report_path=holder/"pins.json"
                report_path.write_bytes(raw)
                env = dict(PATH="/usr/bin:/bin",HOME=str(holder),TMPDIR=str(holder),LANG="C",
                           PROTEUS_TEST_E2D_COLD_V1_REPORT=str(report_path),PROTEUS_TEST_E2D_COLD_V1_REPORT_SHA256=sha(raw))
                observed = h["libtest"](exe,TEST,holder,env,["E2D_COLD_CONFIRMED"])
                x=json.loads(observed["E2D_COLD_CONFIRMED"])
                expected={k:pin[k] for k in ("binding","base_history_revision","base_seal_sha256","fact_count","sqlite_sha256")}
                expected.update(terminal_receipt=terminal["receipt"],pending_attempt=False,read_only=True,closed_rollback_image=True)
                need(x==expected and sha(data(db))==pin["sqlite_sha256"] and
                     {f.name:sha(data(f)) for f in physical.parent.iterdir()}==before,
                     "cold native witness changed the closed accepted state")
                out[case["backend"]]=dict(once=True,pending_attempt=False,cold_copy_no_writes=True,
                                           exact_head=term["current"],terminal_receipt=terminal["receipt"],
                                           writer_receipt_sha256=case["writer_receipt_sha256"],
                                           history_sha256=witness["final_history_sha256"])
    print(json.dumps(dict(result="passed",scope="cold-known-terminal-on-verified-closed-copy",
                          cases=out,fixture_sha256=args.fixture_sha256,no_second_core_process=True),sort_keys=True))


if __name__ == "__main__":
    main()
