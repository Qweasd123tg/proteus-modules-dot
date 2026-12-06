#!/usr/bin/env python3
"""Cross-process proof of native SQLite carrier exclusivity and durable replay.

No runtime Turn is run. Only a new synthetic scope/log is written.
"""
from contextlib import closing
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import select
import shutil
import sqlite3
import subprocess
import tempfile
import uuid

NS = uuid.UUID("19d6057f-74d3-4b11-a1c7-298bd0e4601b")
id_for = lambda s: str(uuid.uuid5(NS, s))
SCOPE, LOG, SESSION, GENERATION = map(id_for, ("scope", "log", "session", "generation"))
STALE = id_for("previous generation")
FIRST, SECOND, MISSING = map(id_for, ("first", "second", "missing"))
BASE_REV, BASE_SEAL = "4", hashlib.sha256(b"private fixture birth seal, not a routed source").hexdigest()
A, B = "a benign accepted-turn example", "a benign terminal fact"
MAX = 96 << 20


def require(ok, details):
    if not ok:
        raise AssertionError(details)


def digest(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX,
            ("not a bounded fixture input", str(path)))
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def command(native, root, operation, *args, generation=GENERATION, base_seal=BASE_SEAL, log_id=LOG):
    return [
        "/usr/bin/bwrap", "--die-with-parent", "--dev", "/dev", "--proc", "/proc",
        "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
        "--ro-bind", str(native), "/fixture-runner/carrier-probe",
        "--bind", str(root), "/fixture", "--tmpfs", "/tmp", "--chdir", "/fixture",
        "--clearenv", "--", "/fixture-runner/carrier-probe",
        operation, "/fixture", SCOPE, log_id, SESSION, generation, BASE_REV, base_seal, *args,
    ]


def row_evidence(root):
    db = root / SCOPE / LOG / "conversation.sqlite"
    require(db.is_file() and not db.is_symlink(), "native probe did not create intended SQLite file")
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        require(conn.execute("PRAGMA quick_check").fetchall() == [("ok",)], "carrier quick_check")
        return [(seq, rid, hashlib.sha256(payload).hexdigest())
                for seq, rid, payload in conn.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence")]


def run(native, root, out):
    trace = out / "calls.ndjson"
    results = {}

    def say(entry):
        with trace.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    def invoke(operation, *args, error=None, broken_stdout=False, **bind):
        argv = command(native, root, operation, *args, **bind)
        if broken_stdout:
            reader, writer = os.pipe()
            os.close(reader)  # Closed before exec; the native CLI's first receipt write must EPIPE.
            try:
                proc = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=writer,
                                      stderr=subprocess.PIPE, text=True, timeout=8)
            finally:
                os.close(writer)
        else:
            proc = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, timeout=8)
        say(dict(operation=operation, args=args, binding=bind, exit=proc.returncode,
                 closed_stdout_pipe=broken_stdout, stdout=proc.stdout, stderr=proc.stderr))
        if broken_stdout:
            require(proc.returncode != 0 and "broken pipe" in proc.stderr.lower(), proc)
            return proc.stderr.strip()
        if error:
            require(proc.returncode != 0 and not proc.stdout and error in proc.stderr, proc)
            return proc.stderr.strip()
        require(proc.returncode == 0 and not proc.stderr, proc)
        return json.loads(proc.stdout)

    require(invoke("init") == {"state": "created"}, "init")
    require(invoke("status", MISSING) == {"state": "verified_absent"}, "positive absence")
    require(row_evidence(root) == [], "init produced an unexpected payload row")
    first_args = (FIRST, "0", "4", "5", A)
    second_args = (SECOND, "1", "5", "5", B)

    with (out / "holder.stderr").open("wb") as log:
        holder = subprocess.Popen(command(native, root, "hold"), stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=log, text=True)
        try:
            require(select.select([holder.stdout], [], [], 8)[0], "native writer ready timeout")
            require(json.loads(holder.stdout.readline()) == {"state": "holding_writer"},
                    "native writer holder failed before takeover checks")
            results["same_generation_busy"] = invoke("commit", *first_args, error="active writer in another process")
            results["stale_generation_busy"] = invoke("commit", *first_args, generation=STALE,
                                                       error="active writer in another process")
            require(row_evidence(root) == [], "a blocked candidate changed the carrier")
            holder.stdin.close()
            require(holder.wait(timeout=8) == 0, "native writer holder failed after close")
            require(json.loads(holder.stdout.readline()) == {"state": "released_writer"}, "holder release")
        finally:
            if holder.poll() is None:
                holder.kill()
                holder.wait(timeout=8)
            if not holder.stdin.closed:
                holder.stdin.close()
            holder.stdout.close()

    results["stale_generation_free_lock"] = invoke("hold", generation=STALE, error="foreign Conversation binding or generation")
    results["foreign_birth_free_lock"] = invoke("hold", base_seal="0" * 64, error="foreign Conversation binding or generation")
    # The native writer commits before the CLI emits the receipt. Under a closed
    # pipe, the CLI cannot publish even its first receipt byte. Recover via a
    # distinct process; this is transport loss, not an interrupted fsync/power test.
    results["ack_pipe_closed_before_exec"] = invoke("commit", *first_args, broken_stdout=True)
    recovered = invoke("status", FIRST)
    require(recovered["state"] == "committed", "cold committed receipt missing")
    original = recovered["receipt"]
    require(original["operation_id"] == FIRST and original["generation"] == GENERATION and
            original["previous"] == {"sequence": 0, "history_revision": 4} and
            original["current"] == {"sequence": 1, "history_revision": 5} and
            re.fullmatch(r"[0-9a-f]{64}", original["record_sha256"]), "first committed receipt")
    first_rows = row_evidence(root)
    require([r[:2] for r in first_rows] == [(1, FIRST)], "first operation did not commit exactly once")

    following = invoke("commit", *second_args)
    require(following["operation_id"] == SECOND and following["generation"] == GENERATION and
            following["previous"] == original["current"] and
            following["current"] == {"sequence": 2, "history_revision": 5}, "second committed receipt")
    before_replay = row_evidence(root)
    require(before_replay[:1] == first_rows and [r[:2] for r in before_replay] == [(1, FIRST), (2, SECOND)],
            "later commit rewrote or duplicated the first physical row")
    require(invoke("commit", *first_args) == original, "same operation after additional row changed receipt")
    require(invoke("status", FIRST) == recovered, "cold receipt after retry changed")
    require(invoke("status", SECOND) == {"state": "committed", "receipt": following}, "second cold receipt")
    require(invoke("status", MISSING) == {"state": "verified_absent"}, "space for absent operation corrupted")
    results["same_id_different_bytes"] = invoke("commit", *first_args[:-1], A + " altered", error="conflicting Conversation operation retry")
    results["same_id_different_predecessor"] = invoke("commit", FIRST, "1", "5", "5", A, error="conflicting Conversation operation retry")
    require(row_evidence(root) == before_replay, "unexpected mutation during same-ID conflict controls")
    return dict(checks=results, first=original, second=following,
                ordered_row_byte_fingerprints=before_replay,
                base_seal_is_synthetic=True, closed_pipe_receipt_recovered=True,
                actual_turn_dispatch_exercised=False, production_route_exercised=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native", type=Path, required=True)
    p.add_argument("--sha256", required=True)
    p.add_argument("--approved-synthetic", action="store_true")
    a = p.parse_args()
    base = Path(__file__).resolve().parent
    require(a.approved_synthetic, "review this fixture before execution")
    require(a.native.is_absolute() and a.native.resolve(strict=True) == a.native
            and digest(a.native) == a.sha256, "exact reviewed carrier probe executable required")
    require(shutil.disk_usage(base).free > 2**31 + 32 * 2**20
            and shutil.disk_usage("/tmp").free > 562036736, "disk headroom")
    out = Path(tempfile.mkdtemp(prefix="run-", dir=base))
    root = out / "fixture"
    root.mkdir(mode=0o700)
    results = run(a.native, root, out)
    results["native_sha256"] = a.sha256
    with (out / "summary.json").open("x", encoding="utf-8") as f:
        json.dump(results, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
