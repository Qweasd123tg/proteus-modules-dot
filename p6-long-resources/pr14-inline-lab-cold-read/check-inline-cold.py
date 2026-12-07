#!/usr/bin/env python3
"""P2 lab only: untraced fresh controller processes; no launch-count claim."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

WORKER_SHA = "a3a3f23388a87adafcfcbfe0e06c8aafb99e5531f62a6cef75c6a1c7bcd39cd5"
SOURCE, EVENT = "lab-inline-cold", "known-synthetic-result"
RESULT = {"count": 3, "sum": 2, "min": -12, "max": 7}
CLEAN_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}


def need(condition, message):
    if not condition:
        raise SystemExit(message)


def pin(path, expected):
    path = path.resolve(strict=True)
    need(re.fullmatch(r"/[a-zA-Z0-9._/-]{1,1023}", str(path)),
         f"binary path must be simple canonical ASCII: {path}")
    with path.open("rb") as binary:
        need(binary.read(4) == b"\x7fELF", f"not a native ELF: {path}")
        binary.seek(0)
        need(hashlib.file_digest(binary, "sha256").hexdigest() == expected,
             f"binary hash differs: {path}")
    return path


def direct(temp, exe, worker, root, store_format, phase, args):
    command = [str(exe), "--root", str(root), "--store-worker", str(worker),
               "--store-format", store_format, *args, "--source", SOURCE, "--event", EVENT]
    completed = subprocess.run(command, cwd=temp, env={**CLEAN_ENV, "HOME": str(temp), "TMPDIR": str(temp)},
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=20)
    need(len(completed.stdout) + len(completed.stderr) <= 16384, f"{phase}: output limit")
    return completed


def case(temp, exe, worker, backend, impl):
    root = temp / "state"
    root.mkdir(mode=0o700)
    store_format = backend + "-execution-log"
    run = direct(temp, exe, worker, root, store_format, "run", [
        "run", "--implementation", impl, "--emit-admission", "--values=-12,7,7",
    ])
    need(run.returncode == 0, f"{backend}: run failed: {run.stderr!r}")
    roots = list(root.iterdir())
    need(len(roots) == 1 and roots[0].name.startswith("aggregate-event-")
         and (roots[0] / "record-store-v1").is_dir(), f"{backend}: unexpected state namespace")
    first, output_bytes = run.stdout.splitlines(keepends=True)
    admission, outcome = json.loads(first), json.loads(output_bytes)
    note = {"kind": "admitted", "execution_id": outcome["execution_id"]}
    need(admission == note and uuid.UUID(note["execution_id"]).int != 0,
         f"{backend}: wrong admission identity")
    receipt = outcome["receipt"]
    input_sha = hashlib.sha256(b'{"values":[-12,7,7]}').hexdigest()
    accepted = {"schema_version": 1, "contract": "aggregate/v1",
                "input_sha256": input_sha, "result": RESULT}
    need(outcome == {"source": SOURCE, "event": EVENT, "contract": "aggregate/v1",
                     "execution_id": admission["execution_id"], "receipt": receipt}
         and receipt["sequence"] == 2 and receipt["accepted"] == accepted
         and uuid.UUID(receipt["operation_id"]).int != 0, f"{backend}: wrong result or receipt")

    # subprocess.run waited for the first controller to exit. No descendant measurement.
    # Give the new reader no input values, result bytes, token or live descriptors.
    show = direct(temp, exe, worker, root, store_format, "show", ["show"])
    need(show.returncode == 0, f"{backend}: show failed: {show.stderr!r}")
    need(show.stdout == output_bytes, f"{backend}: cold receipt bytes changed")

    # Negative lookup only: a distinct empty root lacks an accepted result.
    # This is not a proof of production authorization between principals.
    empty = temp / "empty"
    empty.mkdir(mode=0o700)
    missing = direct(temp, exe, worker, empty, store_format, "missing", ["show"])
    need(missing.returncode != 0 and not missing.stdout and not list(empty.iterdir()),
         f"{backend}: empty binding published or created an outcome")
    return {"backend": store_format, "receipt_bytes": len(output_bytes),
            "receipt_sha256": hashlib.sha256(output_bytes).hexdigest(),
            "execution_id": note["execution_id"], "operation_id": receipt["operation_id"],
            "fresh_controller": True, "compute_launches_measured": False, "empty_lookup": "missing_without_writes"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--lab-sha256", required=True)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    need(re.fullmatch(r"[0-9a-f]{64}", args.lab_sha256), "expected explicit Core ELF SHA-256")
    exe, worker = pin(args.lab, args.lab_sha256), pin(args.store, WORKER_SHA)
    scratch = args.scratch.resolve(strict=True)
    receipt = []
    for backend, impl in [("sqlite", "fold"), ("jsonl", "sorted")]:
        with tempfile.TemporaryDirectory(prefix="p2-inline-", dir=scratch) as temp:
            receipt.append(case(Path(temp).resolve(), exe, worker, backend, impl))
    print(json.dumps({"proof": "P2_lab_inline_receipt_fresh_controller_only", "lab_sha256": args.lab_sha256,
                      "worker_sha256": WORKER_SHA, "cases": receipt}, indent=2))


if __name__ == "__main__":
    main()
