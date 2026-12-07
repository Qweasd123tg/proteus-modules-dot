#!/usr/bin/env python3
"""Private PR10f StageDb all-or-nothing and external expected-identity probe."""
import argparse
from contextlib import closing, suppress
import hashlib
import json
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def digest(s):
    return hashlib.sha256(s).hexdigest()

def canonical_files(path):
    assert path.is_file() and not path.is_symlink()
    found = {"main": sha(path)}
    for suffix in ("-journal", "-wal"):
        f = path.with_name(path.name + suffix)
        if f.is_file() and f.stat().st_size:
            found[suffix] = sha(f)
    return found

def physical(path, read_only=True):
    uri = path.as_uri() + ("?mode=ro" if read_only else "?mode=rw")
    with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
        db.execute("BEGIN")
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        names = [name for (name,) in db.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        manifest = db.execute(
            "SELECT singleton,format,scope,log_id,incarnation,source_manifest,row_count,seal_sha256 FROM stage_manifest"
        ).fetchall() if "stage_manifest" in names else []
        rows = db.execute(
            "SELECT sequence,record_id,payload FROM journal ORDER BY sequence"
        ).fetchall() if "journal" in names else []
        return names, manifest, rows

def framed(h, field):
    h.update(len(field).to_bytes(8, "big"))
    h.update(field)

def independent_seal(fields, rows):
    h = hashlib.sha256(b"proteus-record-store\0")
    for field in fields:
        framed(h, field.encode() if isinstance(field, str) else field)
    for seq, key, body in rows:
        h.update(b"\1")
        h.update(seq.to_bytes(8, "big"))
        framed(h, key.encode())
        framed(h, body)
    h.update(b"\0")
    h.update(len(rows).to_bytes(8, "big"))
    return h.hexdigest()

def gate_paths(home):
    return (home / "writer-entered", home / "writer-release")

def wait_gate(proc, marker, stdout):
    deadline = time.monotonic() + 9
    while time.monotonic() < deadline:
        if marker.is_file():
            time.sleep(.04)
            assert not stdout.stat().st_size, "writer declared success before committing held batch"
            assert proc.poll() is None, "writer exited before held transaction can be observed"
            return
        assert proc.poll() is None, "writer failed before gate; see local stderr"
        time.sleep(.015)
    raise TimeoutError("writer did not reach the gate")

def gate_probe_read_only(path):
    # Another process must never see the held transaction as a published
    # stage. An empty schema and a transient SQLite busy read are acceptable.
    # Do not fall back to immutable=1; that can hide actual rollback journals.
    try:
        names, manifest, rows = physical(path)
    except sqlite3.OperationalError as e:
        if e.sqlite_errorcode not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise
        return "busy"
    assert names == [] and manifest == [] and rows == [], "uncommitted schema or row became visible"
    return "empty"

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("driver", "export", "work"):
        ap.add_argument("--" + name, required=True, type=Path)
    ap.add_argument("--driver-sha", required=True)
    ap.add_argument("--export-sha", required=True)
    args = ap.parse_args()
    driver = args.driver.resolve(strict=True)
    source = args.export.resolve(strict=True)
    assert sha(driver) == args.driver_sha and sha(source) == args.export_sha
    assert not args.work.is_symlink()
    root = args.work.resolve()
    root.mkdir(mode=0o700)
    assert shutil.disk_usage(root).free >= 2**31
    assert shutil.disk_usage("/tmp").free >= 562036736
    assert not driver.is_relative_to(root) and not source.is_relative_to(root)
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "TZ": "UTC", "HOME": str(root)}
    export = root / "verified-export.json"
    with export.open("xb") as f:
        f.write(source.read_bytes())
    assert sha(export) == args.export_sha

    scope, log, incarnation = (f"00000000-0000-4000-8000-{i:012}" for i in (300, 301, 302))
    labels = ("good", "kill", "retry", "collision", "invalid-export-sha", "duplicate-key", "other-scope", "other-incarnation")
    dirs = {n: root / n for n in labels}
    for home in dirs.values():
        home.mkdir(mode=0o700)
    db = {n: home / "conversation.sqlite" for n, home in dirs.items()}
    receipt = {n: home / "receipt.json" for n, home in dirs.items()}

    def cmdwrite(n, *, held=False, db_path=None, export_path=export, export_hash=args.export_sha,
                 chosen_scope=scope, chosen_incarnation=incarnation):
        cmd = [driver, "write", db_path or db[n], chosen_scope, log, chosen_incarnation,
               export_hash, export_path, receipt[n]]
        return cmd + (["--hold-before", "2", *gate_paths(dirs[n])] if held else [])

    def run(cmd, *, good, label):
        completed = subprocess.run(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=10, check=False)
        (root / f"{label}.stderr").write_bytes(completed.stderr)
        (root / f"{label}.stdout").write_bytes(completed.stdout)
        if good:
            assert completed.returncode == 0, (label, completed.returncode, completed.stderr[:600])
        else:
            assert completed.returncode > 0, (label, completed.returncode)
            assert not completed.stdout and completed.stderr, (label, completed.stdout[:600])
            assert b"verified_absent" not in completed.stderr.lower(), (label, completed.stderr[:600])
        return completed

    def held(name, kill=False, expected_error=None, **opts):
        home = dirs[name]
        out = home / "writer.stdout"
        with out.open("xb") as stdout, (home / "writer.stderr").open("xb") as stderr:
            proc = subprocess.Popen(cmdwrite(name, held=True, **opts), cwd=root, env=env,
                                    stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
            try:
                marker, release = gate_paths(home)
                wait_gate(proc, marker, out)
                assert db[name].is_file() and not receipt[name].exists()
                while_held = gate_probe_read_only(db[name])
                assert proc.poll() is None and not receipt[name].exists()
                if kill:
                    proc.kill()  # exact child PID, never another fixture or process group
                    assert proc.wait(timeout=3) == -signal.SIGKILL
                    assert not out.stat().st_size and not receipt[name].exists()
                else:
                    with release.open("x"):
                        pass
                    status = proc.wait(timeout=8)
                    stderr_text = (home / "writer.stderr").read_text()
                    if expected_error:
                        assert status > 0 and not out.stat().st_size and not receipt[name].exists()
                        assert expected_error in stderr_text, stderr_text
                    else:
                        assert status == 0, stderr_text[:800]
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=3)
        return while_held

    release_visibility = held("good", kill=False)
    cut_visibility = held("kill", kill=True)
    valid = json.loads(receipt["good"].read_bytes())
    assert valid["scope"] == scope and valid["log_id"] == log and valid["incarnation"] == incarnation
    assert valid["export_file_sha256"] == args.export_sha
    assert re.fullmatch(r"[0-9a-f]{64}", valid["seal_sha256"])
    good_files = canonical_files(db["good"])

    good_verify = run([driver, "verify", db["good"], receipt["good"]], good=True, label="good-verification")
    second_verify = run([driver, "verify", db["good"], receipt["good"]], good=True, label="good-second-verification")
    assert good_verify.stdout == second_verify.stdout
    names, man, rows = physical(db["good"])
    assert names == ["journal", "stage_manifest"] and len(man) == 1
    assert isinstance(valid["rows"], int) and len(rows) == valid["rows"] >= 2
    assert [seq for seq, row_id, payload in rows] == list(range(1, len(rows)+1))
    assert len({row_id for seq, row_id, payload in rows}) == len(rows)
    assert all(isinstance(payload, bytes) and payload for seq, row_id, payload in rows)
    row = man[0]
    assert row[0] == 1 and row[2:5] == (scope, log, incarnation)
    assert row[0:2] == (1, "sqlite-conversation-stage/v0") and isinstance(row[5], bytes)
    assert json.loads(row[5]) == valid["source_manifest"] and row[6:] == (len(rows), valid["seal_sha256"])
    assert independent_seal(row[1:6], rows) == valid["seal_sha256"]
    source_rows = json.loads(export.read_bytes())["rows"]
    assert [json.loads(body) for seq, key, body in rows] == source_rows
    assert [key for seq, key, body in rows] == [fact["record_id"] for fact in source_rows]
    checked = json.loads(good_verify.stdout)
    assert checked == dict(verified=True, rows=len(rows), seal_sha256=valid["seal_sha256"],
                           last_selected_source_seq=source_rows[-1]["session_seq"], complete_session=False)

    cut_files = canonical_files(db["kill"])
    cut_result = run([driver, "verify", db["kill"], receipt["good"]], good=False, label="killed-unsealed")
    assert canonical_files(db["kill"]) == cut_files
    assert any(k in cut_result.stderr for k in (b"unexpected sidecar", b"incorrect SQLite stage schema")), cut_result.stderr
    # Check recovery on a private second file, not on the artifact under test.
    def confirm_empty(case):
        old = db[case]
        history = canonical_files(old)
        recovery = root / f"{case}-recovery"
        recovery.mkdir(mode=0o700)
        recovered = recovery / old.name
        shutil.copyfile(old, recovered)
        for suffix in ("-journal", "-wal"):
            sidecar = old.with_name(old.name + suffix)
            if sidecar.is_file():
                shutil.copyfile(sidecar, recovered.with_name(recovered.name + suffix))
        assert physical(recovered, read_only=False) == ([], [], [])
        assert canonical_files(old) == history
    confirm_empty("kill")

    duplicate = root / "duplicate-key-export.json"
    repeated = json.loads(export.read_bytes())
    repeated["rows"][1]["record_id"] = repeated["rows"][0]["record_id"]
    duplicate.write_text(json.dumps(repeated, separators=(",",":"))+"\n")
    duplicate_visibility = held("duplicate-key", expected_error="UNIQUE constraint failed",
                                export_path=duplicate, export_hash=sha(duplicate))
    duplicate_result = run([driver, "verify", db["duplicate-key"], receipt["good"]],
                           good=False, label="duplicate-key-unsealed")
    assert b"incorrect SQLite stage schema" in duplicate_result.stderr
    confirm_empty("duplicate-key")

    failed = {}
    for idx, field in enumerate(("scope", "log_id", "incarnation", "source_manifest", "seal_sha256")):
        other = ((f"ffffffff-ffff-4fff-8fff-{idx:012}") if idx < 3
                 else digest(f"wrong-{field}".encode()))
        if field == "source_manifest":
            other = valid["source_manifest"] | {"session_id": "ffffffff-ffff-4fff-8fff-ffffffffffff"}
        assert valid[field] != other
        candidate = valid | {field: other}
        altered = root / f"wrong-{field}.json"
        altered.write_text(json.dumps(candidate)+"\n")
        result = run([driver, "verify", db["good"], altered], good=False, label=f"wrong-{field}")
        assert canonical_files(db["good"]) == good_files
        failed[field] = result.stderr.decode("utf-8").strip()
    assert all("SQLite stage manifest mismatch" in problem for problem in failed.values()), failed

    # Real independently sealed receipts from the wrong scope/incarnation.
    # The expected receipt itself is well-formed and independently usable.
    for n, arg in (("other-scope", "chosen_scope"), ("other-incarnation", "chosen_incarnation")):
        wrong_id = "87616d8c-9178-4bde-99ce-c577c629bbad"
        run(cmdwrite(n, **{arg: wrong_id}), good=True, label=f"{n}-write")
        run([driver, "verify", db[n], receipt[n]], good=True, label=f"{n}-own-verification")
        alternate = canonical_files(db[n])
        assert alternate != good_files
        for actual, expected, reverse in ((db["good"], receipt[n], "forward"),
                                          (db[n], receipt["good"], "reverse")):
            mismatch = run([driver, "verify", actual, expected], good=False, label=f"{n}-{reverse}")
            assert b"SQLite stage manifest mismatch" in mismatch.stderr
        assert canonical_files(db[n]) == alternate and canonical_files(db["good"]) == good_files

    changed = root / "changed.sqlite"
    shutil.copyfile(db["good"], changed)
    with closing(sqlite3.connect(changed.as_uri()+"?mode=rw", uri=True)) as copy:
        cur = copy.execute("UPDATE journal SET payload=? WHERE sequence=2", (rows[1][2]+b" ",))
        assert cur.rowcount == 1
        copy.commit()
    altered_bytes = canonical_files(changed)
    corrupt = run([driver, "verify", changed, receipt["good"]], good=False, label="content-fingerprint")
    assert b"SQLite stage content seal mismatch" in corrupt.stderr
    assert canonical_files(changed) == altered_bytes

    no_db = root / "missing.sqlite"
    absent_result = run([driver, "verify", no_db, receipt["good"]], good=False, label="missing-file")
    assert not no_db.exists() and b"No such file or directory" in absent_result.stderr
    run(cmdwrite("collision", db_path=db["good"]), good=False, label="refuse-replacement")
    assert not receipt["collision"].exists() and canonical_files(db["good"]) == good_files
    run(cmdwrite("invalid-export-sha", export_hash=digest(b"incorrect export pin")), good=False,
        label="wrong-export-sha")
    assert not receipt["invalid-export-sha"].exists() and not db["invalid-export-sha"].exists()

    run(cmdwrite("retry"), good=True, label="retry-fresh-path")
    second = json.loads(receipt["retry"].read_bytes())
    assert valid == second
    assert physical(db["retry"]) == (names, man, rows)
    run([driver, "verify", db["retry"], receipt["retry"]], good=True, label="retry-verification")
    assert sha(driver) == args.driver_sha and sha(export) == args.export_sha and sha(source) == args.export_sha
    report = dict(schema="proteus-pr10f-stage-faults/v0", driver_sha256=args.driver_sha,
                  source_sha256=args.export_sha, rows=len(rows), seal_sha256=valid["seal_sha256"],
                  gated_release_visibility=release_visibility, gated_kill_visibility=cut_visibility,
                  gated_cut_receipt_absent=True, independent_recovery_copy_empty=True,
                  duplicate_key_rollback_empty=True, locked_read_during_failed_batch=duplicate_visibility,
                  python_recomputed_seal=True,
                  correct_reader_exit_status=good_verify.returncode,
                  unavailable_read_status="error_without_verified_output",
                  wrong_expected_fields_rejected=sorted(failed), edited_payload_rejected=True,
                  missing_not_created=True, independently_valid_cross_identity_receipts_rejected=4,
                  wrong_export_sha_not_written=True,
                  existing_path_not_replaced=True, fresh_retry_matches=True,
                  original_binary_and_input_unchanged=True, power_loss_claim=False)
    with (root / "result.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
