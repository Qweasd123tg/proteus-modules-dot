#!/usr/bin/env python3
"""Exact typed attempt-store route QA, native process on private synthetic copies."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile

STAGE_EXE = "30fa038240ffe350f9b0c172890db407002f4a20ed98e757a3d960397948d0d9"
CASES = {
    "jsonl": (
        "9b037a3c46638dc1036ef80e45d66d6ee740315634801052fe8021c44dbe25d5",
        "7f6b00dd712ddcbbbbbe2eafce982765e809db89a8ee85787272f7d4571aa9ba",
        "9bb2f35a15050137ba8f7cccfbc908682092b9a712a26a69452d76a59a82e8bf",
    ),
    "sqlite": (
        "50fe4d6006ac6b9a12298901f80f6f054e680e8b067915cb8f635918bcbe4873",
        "81b64c5b91c991c94e204f57a0985b188b717028df935427a45c53cc82646704",
        "e22ebb6c8ec80aefe2b0ce1b4ae9ca65ef124b2b036793b383a4d96484db001f",
    ),
}


def require(value, label):
    if not value:
        raise AssertionError(label)


def seal(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1 and
            path.stat().st_size <= 96 << 20, ("bad fixture data", str(path)))
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def write(path, data):
    with path.open("xb") as f:
        f.write(data)


def collect(directory):
    return {p.relative_to(directory).as_posix(): seal(p) if p.is_file() else None
            for p in directory.rglob("*")}


def process(native, extractor, case, root, label, verb, *, control="marker", birth="birth", auth="authority",
            authority_pin=None, fail=None):
    approved = case / auth / "selection.json"
    pin = authority_pin if authority_pin is not None else seal(approved)
    argv = [
        "/usr/bin/bwrap", "--die-with-parent", "--dev", "/dev", "--proc", "/proc",
        "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
        "--ro-bind", str(native), "/qa/route-attempt-probe",
        "--ro-bind", str(extractor), "/verifier/verify-stage",
        "--ro-bind", str(case / auth), "/trusted",
        "--ro-bind", str(case / control), "/migration",
        "--ro-bind", str(case / birth), "/birth",
        "--ro-bind", str(case / "legacy-stock-copy"), "/legacy-sessions",
        "--bind", str(root), "/fixture", "--tmpfs", "/tmp", "--chdir", "/fixture",
        "--clearenv", "--", "/qa/route-attempt-probe", verb, pin, "/fixture",
    ]
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=12)
    write(case / f"{label}.trace.json", encode({
        "verb": verb, "status": result.returncode, "stdout": result.stdout.decode("utf-8", "replace"),
        "stderr": result.stderr.decode("utf-8", "replace"),
    }))
    if fail is None:
        require(result.returncode == 0 and not result.stderr.strip(), result)
        report = json.loads(result.stdout)
        require(report["dispatch_performed"] is False and report["runtime_route"] is False, report)
        return report
    stderr = result.stderr.decode("utf-8", "replace")
    require(result.returncode == 1 and not result.stdout.strip() and fail in stderr,
            ("expected exact route refusal", fail, result))
    return stderr


def probe(native, extractor, marker_root, stage_root, out, backend):
    marker_pin, stage_pin, receipt_pin = CASES[backend]
    marker_path, = (marker_root / backend / "prospective-activation-copy" / "config" / "sessions").glob(
        "*/*.storage-control.json"
    )
    stage = stage_root / backend / "stage.sqlite"
    receipt = stage.with_name("receipt.json")
    require((seal(marker_path), seal(stage), seal(receipt)) == CASES[backend],
            "need exact already verified sources")
    act = json.loads(marker_path.read_bytes())["migration_activation"]
    require(act["destination_receipt_sha256"] == receipt_pin and act["source_revision"] ==
            {"session_seq":16, "history_revision":4}, "genuine closed synthetic migration boundary")
    case = out / backend
    case.mkdir(mode=0o700)
    for name in ("marker", "birth", "authority", "empty-marker", "unrecognized-marker",
                 "authority-unrecognized", "birth-wrong", "unset-destination", "real-destination",
                 "stale-destination"):
        (case / name).mkdir(mode=0o700)
    # Deliberately leave a valid legacy-compatible rollback copy visible, but
    # read-only and never named by the trusted authorization. Nothing in the
    # native route wrapper knows this mount or links an old storage adapter.
    donor = marker_root / backend / "rollback-with-original-control"
    shutil.copytree(donor, case / "legacy-stock-copy", symlinks=False)
    old_immutability = collect(case / "legacy-stock-copy")
    write(case / "marker" / "control.json", marker_path.read_bytes())
    write(case / "birth" / "stage.sqlite", stage.read_bytes())
    write(case / "birth" / "receipt.json", receipt.read_bytes())
    authority = dict(version=1, marker_sha256=marker_pin, stage_sqlite_sha256=stage_pin,
                     approved_activation=act)
    write(case / "authority" / "selection.json", encode(authority))

    # Pin the intentionally malformed marker byte-for-byte so this exercises
    # strict native shape validation, not a generic digest mismatch.
    extra = json.loads(marker_path.read_bytes())
    extra["migration_activation"]["legacy_path"] = "/legacy-sessions"
    raw_extra = encode(extra)
    write(case / "unrecognized-marker" / "control.json", raw_extra)
    write(case / "authority-unrecognized" / "selection.json",
          encode(dict(authority, marker_sha256=hashlib.sha256(raw_extra).hexdigest())))
    write(case / "birth-wrong" / "stage.sqlite", stage.read_bytes())
    write(case / "birth-wrong" / "receipt.json", receipt.read_bytes() + b"\n")
    empty = case / "unset-destination"
    errors = {}
    for label, kwargs, message in (
        ("untrusted-authority", {"authority_pin":"0"*64}, "wrong independently pinned authority"),
        ("missing-marker", {"control":"empty-marker"}, "selected activation marker missing"),
        ("unexpected-marker-field", {"control":"unrecognized-marker","auth":"authority-unrecognized"},
         "unknown field `legacy_path`"),
        ("wrong-birth-receipt", {"birth":"birth-wrong"}, "selected stage receipt digest differs"),
        ("valid-route-missing-slot", {}, "selected destination did not open; legacy fallback is disabled"),
    ):
        errors[label] = process(native, extractor, case, empty, label, "admit", fail=message, **kwargs)
        require(not collect(empty), ("the refusal created a store", label))

    stale = case / "stale-destination"
    foreign = process(native, extractor, case, stale, "setup-foreign-incarnation", "seed-foreign")
    require(foreign["generation"] != act["destination_incarnation"], "fixture stale incarnation")
    foreign_db, = stale.rglob("conversation.sqlite")
    foreign_snapshot = seal(foreign_db)
    errors["stale-destination-incarnation"] = process(
        native, extractor, case, stale, "stale-destination-incarnation", "admit",
        fail="foreign Conversation binding or generation",
    )
    require(seal(foreign_db) == foreign_snapshot, "foreign store was altered")

    real = case / "real-destination"
    boot = process(native, extractor, case, real, "setup-selected", "seed-correct")
    require(boot["generation"] == act["destination_incarnation"] and
            boot["birth_seal"] == act["destination_seal_sha256"] and
            boot["birth_history_revision"] == 4, "host binding not tied to actual birth")
    opened = process(native, extractor, case, real, "selected-attempt-admission", "admit")
    require(opened["state"] == "opened_one_fact" and opened["fact_count"] == 1, opened)
    db, = real.rglob("conversation.sqlite")
    require(db == real / act["destination_scope"] / act["destination_log_id"] / "conversation.sqlite",
            "native route used another destination or generation-specific path")
    accepted_db = seal(db)
    cold = process(native, extractor, case, real, "cold-unconfirmed", "cold")
    retry = process(native, extractor, case, real, "retry-unconfirmed", "admit")
    require(cold == retry and retry["state"] == "unconfirmed_do_not_redispatch" and retry["fact_count"] == 1,
            "recovery/retry lost the opened witness or repeated a fact")
    require(seal(db) == accepted_db, "cold status/exact retry rewrote durable attempt DB")
    require(collect(case / "legacy-stock-copy") == old_immutability, "legacy candidate mutated")
    require((seal(marker_path), seal(stage), seal(receipt)) == CASES[backend],
            "source proof inputs changed")
    return dict(source_backend=backend, control_sha256=marker_pin, prepared_db_sha256=stage_pin,
                prepared_receipt_sha256=receipt_pin, attempt_db_sha256=accepted_db,
                positive=opened, cold=cold, rejected=errors,
                legacy_fallback_mounted_readonly_and_not_wired=True,
                production_routing_or_real_agent_turn=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("native", "extractor", "staged", "activation_qa"):
        p.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
    p.add_argument("--native-sha256", required=True)
    p.add_argument("--approved-synthetic", action="store_true")
    a = p.parse_args()
    require(a.approved_synthetic, "fixture must be deliberately approved by caller")
    work = Path(__file__).resolve().parent
    for path in (a.native, a.extractor, a.staged, a.activation_qa):
        require(path.is_absolute() and path == path.resolve(strict=True) and
                not path.is_relative_to(work) and not work.is_relative_to(path), "separate canonical input required")
    require(seal(a.native) == a.native_sha256 and seal(a.extractor) == STAGE_EXE, "exact pinned binaries required")
    require(shutil.disk_usage(work).free > 2**31 + 32 * 2**20 and
            shutil.disk_usage("/tmp").free > 562036736, "disk headroom")
    out = Path(tempfile.mkdtemp(prefix="selected-route-run.", dir=work))
    report = [probe(a.native, a.extractor, a.activation_qa, a.staged, out, b, )
              for b in ("jsonl", "sqlite")]
    write(out / "summary.json", encode(report) + b"\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
