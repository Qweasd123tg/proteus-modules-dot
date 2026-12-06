#!/usr/bin/env python3
"""Private native-activation witness over sealed synthetic PR05e copies only."""
from pathlib import Path
import argparse
import fcntl
import json
import shutil
import subprocess
import tempfile

import legacy_fixture as fx

VIRTUAL_SOURCE = "/fixture"
VIRTUAL_STAGE = "/fixture/prepared"
MARKER_FIELD = fx.PROBE_FIELD
STAGED_PINS = {
    "jsonl": ("7f6b00dd712ddcbbbbbe2eafce982765e809db89a8ee85787272f7d4571aa9ba",
              "9bb2f35a15050137ba8f7cccfbc908682092b9a712a26a69452d76a59a82e8bf"),
    "sqlite": ("81b64c5b91c991c94e204f57a0985b188b717028df935427a45c53cc82646704",
               "e22ebb6c8ec80aefe2b0ce1b4ae9ca65ef124b2b036793b383a4d96484db001f"),
}


def visible_slot(short):
    return f"{fx.CONFIG}/sessions/{fx.KEY}/{short}"


def legacy_actor_parameters(slot, sid):
    return dict(config_root=fx.CONFIG, workspace_path=fx.WORKSPACE,
                session_id=sid,
                parent_session_id=json.loads((slot / "session.json").read_bytes()).get("parent_session_id"))


def run_supervisor(native, area, candidate, argv, log, *, ok, expected=None):
    """One pinned native subprocess, same logical source paths as legacy actor.
    Source and candidate are independent and spectators cannot access either donor.
    """
    cmd = [
        "/usr/bin/bwrap", "--die-with-parent", "--dev", "/dev", "--proc", "/proc",
        "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
        "--ro-bind", str(native), "/runner/native-supervisor",
        "--bind", str(area), VIRTUAL_SOURCE, "--ro-bind", str(candidate), VIRTUAL_STAGE,
        "--tmpfs", "/tmp", "--chdir", fx.WORKSPACE, "--clearenv",
        "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", VIRTUAL_SOURCE, "--",
        "/runner/native-supervisor", *argv,
    ]
    out = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=12)
    log.write(fx.encoded(dict(supervisor_args=argv, exit=out.returncode,
                              stdout=out.stdout.decode("utf-8", "replace"),
                              stderr=out.stderr.decode("utf-8", "replace"))) + b"\n")
    log.flush()
    if ok:
        fx.require(out.returncode == 0 and out.stdout.strip(), out.stderr)
        return json.loads(out.stdout)
    fx.require(out.returncode == 1 and not out.stdout.strip(), (out.returncode, out.stdout, out.stderr))
    if expected is not None:
        fx.require(expected in out.stderr.decode("utf-8", "replace"), out.stderr)
    return out.stderr.decode("utf-8", "replace")


def old_before_switch(worker, area, backend, short, sid, args, log, native_while_held):
    """Read legacy source boundary and prove an existing writer excludes native."""
    path = visible_slot(short)
    with fx.actor(worker, area, backend, "old-source-positive", log) as old:
        info = old.ok("open", path=path)["descriptor"]
        session = info["session"]
        fx.require(session["session_id"] == sid and info["local_path"] == path,
                   "legacy source does not match intended slot")
        fx.require(old.ok("create", **args)["descriptor"]["session"] == session,
                   "same-ID legacy control positive")
        first = old.ok("acquire_writer", session=session)
        second = old.ok("acquire_writer", session=session)
        fx.require(first["revision"] == second["revision"] == fx.EXPECTED_REVISION,
                   "before-switch legacy revision")
        fx.require(first["lease"]["generation"] == second["lease"]["generation"] and
                   first["lease"]["token"] != second["lease"]["token"], "old owner token split")
        snap = old.ok("open_snapshot", session=session)["snapshot"]
        fx.require(snap["revision"] == fx.EXPECTED_REVISION and len(snap["content_sha256"]) == 64,
                   "exact old snapshot")
        fx.require(old.ok("release_snapshot", snapshot=snap) == {"result": "done"}, "release snapshot")
        native_while_held(snap, "while-two-tokens")
        fx.require(old.ok("release_writer", lease=first["lease"]) == {"result": "done"}, "release one")
        native_while_held(snap, "while-one-token")
        fx.require(old.ok("release_writer", lease=second["lease"]) == {"result": "done"}, "release last")
    return session, snap


def prove_guard_released(slot, short):
    lock = slot.parent / f".{short}.write.lock"
    fx.require(lock.is_file() and not lock.is_symlink(), "slot lock must have stable identity")
    with lock.open("r+b") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    # Ensure none of the subsequent protocol probes accidentally run under a guard.
    return lock.stat().st_dev, lock.stat().st_ino


def old_after_switch(worker, area, backend, short, saved_session, args, log):
    with fx.actor(worker, area, backend, "fresh-old-after-native-unlock", log) as old:
        reason = f"unknown field `{MARKER_FIELD}`"
        results = {
            "open": old.denied("open", reason, path=visible_slot(short)),
            "acquire_saved_locator": old.denied("acquire_writer", reason, session=saved_session),
            "create_same_session_id": old.denied("create", reason, **args),
        }
    fx.require(all("active writer in another process" not in r for r in results.values()),
               "post-activation denial must not be due to a live guard")
    return results


def old_in_separate_rollback_tree(worker, case, activated_slot, backend, short, stable,
                                  legacy_control, control_name, saved_session, log):
    rollback = case / "rollback-with-original-control"
    copied_slot, copied_control = fx.replica(rollback, activated_slot, short, stable, legacy_control,
                                            control_name=control_name)
    with fx.actor(worker, rollback, backend, "old-rollback-copy", log) as old:
        info = old.ok("open", path=visible_slot(short))["descriptor"]
        fx.require(info["session"] == saved_session, "rollback moved source locator")
        again = old.ok("acquire_writer", session=saved_session)
        fx.require(again["revision"] == fx.EXPECTED_REVISION, "rollback copy history")
        fx.require(old.ok("release_writer", lease=again["lease"]) == {"result": "done"}, "release rollback")
    fx.unchanged(copied_slot, stable)
    fx.require(copied_control.read_bytes() == legacy_control, "rollback old control changed")

def prepare_requests(area, candidate, backend, sid, stale_baseline, stable):
    requests = area / "requests"
    requests.mkdir(mode=0o700)
    # Separate read-only bind covers this program's mountpoint.
    (area / "prepared").mkdir(mode=0o700)
    stage = candidate / "stage.sqlite"
    receipt = candidate / "receipt.json"
    stage_sha = fx.sha(stage, 96 << 20)
    receipt_sha = fx.sha(receipt)
    semantic = json.loads(receipt.read_bytes())["source_manifest"]
    source_boundary = semantic["source_last_seq"], semantic["source_history_revision"]
    fx.require(source_boundary == (16, 4) and semantic["session_id"] == sid,
               "destination stage must be from the same source session/extent")
    fx.require(len(semantic["typed_records_sha256"]) == 64, "destination typed source attestation")
    legacy_bytes = stale_baseline.read_bytes()
    plan = dict(
        source_backend=backend,
        source_session_id=sid,
        source_control=json.loads(legacy_bytes),
        source_control_sha256=fx.sha(stale_baseline),
        source_revision=fx.EXPECTED_REVISION,
        source_typed_records_sha256=semantic["typed_records_sha256"],
        destination_receipt_sha256=receipt_sha,
        source_files=stable,
    )
    return requests, stage_sha, receipt_sha, legacy_bytes, plan


def source_inventory(slot, backend, immutable):
    # Legacy OpenSnapshot may regenerate the separately excluded disposable
    # catalog, which still needs a byte pin if the current supervisor expects
    # an exhaustive per-slot inventory. The two permitted SQLite lock-only
    # sidecars are the only exclusions from the versioned plan.
    fx.unchanged(slot, immutable)
    ignored = {"journal.sqlite-wal", "journal.sqlite-shm"} if backend == "sqlite" else set()
    observed = {}
    for item in sorted(slot.rglob("*")):
        fx.require(not item.is_symlink(), "unexpected source symlink")
        rel = item.relative_to(slot).as_posix()
        if item.is_dir():
            continue
        if rel not in ignored:
            observed[rel] = fx.sha(item)
    fx.require(set(observed) <= immutable.keys() | {".storage-catalog-v1.json"},
               ("unexpected synthetic source outputs", sorted(set(observed) - immutable.keys())))
    return observed


def supervisor_request(short, requests, name, plan):
    file = requests / f"{name}.json"
    fx.write_new(file, fx.encoded(plan) + b"\n")
    return [
        "--offline-fixture", VIRTUAL_SOURCE, visible_slot(short),
        f"{VIRTUAL_SOURCE}/requests/{file.name}", fx.sha(file),
        f"{VIRTUAL_STAGE}/stage.sqlite", f"{VIRTUAL_STAGE}/receipt.json",
    ]


def verify_candidate_unchanged(candidate, stage_sha, receipt_sha):
    fx.require(fx.sha(candidate / "stage.sqlite", 96 << 20) == stage_sha and
               fx.sha(candidate / "receipt.json") == receipt_sha,
               "native supervisor changed the sealed candidate or receipt")
    fx.require(sorted(p.name for p in candidate.iterdir()) == ["receipt.json", "stage.sqlite"],
               "native supervisor created a sidecar next to a closed destination")


def probe_backend(worker, native, donor_root, stage_root, output, backend, log):
    sid, short, original_control, *_ = fx.CASES[backend]
    donor, donor_control, stable = fx.get_donor(donor_root, backend)
    case = output / backend
    case.mkdir(mode=0o700)
    area = case / "prospective-activation-copy"
    slot, control = fx.replica(area, donor, short, stable, donor_control.read_bytes(),
                              control_name=donor_control.name)
    # Candidate bytes are copied separately into test scratch (not the donor,
    # not another lane's stage), then exposed read-only to native CLI.
    source_candidate = stage_root / backend
    fx.require((fx.sha(source_candidate / "stage.sqlite", 96 << 20),
                fx.sha(source_candidate / "receipt.json")) == STAGED_PINS[backend],
               "only the exact audited prospective destination is admitted")
    candidate = case / "prepared"
    candidate.mkdir(mode=0o700)
    stage_bytes = (source_candidate / "stage.sqlite").read_bytes()
    receipt_bytes = (source_candidate / "receipt.json").read_bytes()
    fx.require(len(stage_bytes) <= 96 << 20 and len(receipt_bytes) <= fx.LIMIT,
               "sealed candidate exceeds test bounds")
    fx.write_new(candidate / "stage.sqlite", stage_bytes)
    fx.write_new(candidate / "receipt.json", receipt_bytes)
    requests, stage_sha, receipt_sha, old_bytes, base_plan = prepare_requests(
        area, candidate, backend, sid, control, stable
    )
    fx.require(stage_sha == fx.sha(source_candidate / "stage.sqlite", 96 << 20) and
               receipt_sha == fx.sha(source_candidate / "receipt.json"),
               "isolated prepared copy differs from pinned input")
    args = legacy_actor_parameters(slot, sid)
    evidence = {}

    def under_legacy_guard(old_snapshot, label):
        old_hash = old_snapshot["content_sha256"]
        argv = supervisor_request(short, requests, label,
                                  dict(base_plan, source_content_sha256=old_hash,
                                       source_files=source_inventory(slot, backend, stable)))
        evidence[label] = run_supervisor(native, area, candidate, argv, log, ok=False,
                                         expected="active writer in another process")
        fx.require(fx.sha(control) == original_control, "changed old control on acquire contention")

    saved, snapshot = old_before_switch(worker, area, backend, short, sid, args, log,
                                        under_legacy_guard)
    source_lock = prove_guard_released(slot, short)
    fx.unchanged(slot, stable)
    final_files = source_inventory(slot, backend, stable)
    correct_plan = dict(base_plan, source_content_sha256=snapshot["content_sha256"],
                        source_files=final_files)

    # A stale source byte seal is rejected even when the old lock is free.
    stale_files = dict(final_files, **{f"journal.{backend}": "0" * 64})
    stale_plan = dict(correct_plan, source_files=stale_files)
    stale_request = supervisor_request(short, requests, "stale-source", stale_plan)
    evidence["stale-source"] = run_supervisor(native, area, candidate, stale_request, log, ok=False,
                                             expected="source file digest mismatch")
    fx.require(fx.sha(control) == original_control, "stale plan changed control")
    fx.unchanged(slot, stable)
    wrong_receipt = supervisor_request(short, requests, "wrong-receipt",
                                       dict(correct_plan, destination_receipt_sha256="0" * 64))
    evidence["wrong-receipt"] = run_supervisor(native, area, candidate, wrong_receipt, log, ok=False,
                                              expected="destination receipt digest mismatch")
    fx.require(fx.sha(control) == original_control, "wrong receipt changed control")
    stale_revision = supervisor_request(
        short, requests, "stale-revision",
        dict(correct_plan, source_revision=dict(session_seq=15, history_revision=3)),
    )
    evidence["stale-revision"] = run_supervisor(
        native, area, candidate, stale_revision, log, ok=False,
        expected="destination manifest differs from pinned source")
    fx.require(fx.sha(control) == original_control, "stale revision changed control")

    launch = supervisor_request(short, requests, "activate-once", correct_plan)
    changed = run_supervisor(native, area, candidate, launch, log, ok=True)
    fx.require(changed.get("outcome") == "activated", ("activation response", changed))
    activated_sha = fx.sha(control)
    receipt = json.loads((candidate / "receipt.json").read_bytes())
    fx.require(changed.get("control_sha256") == activated_sha and changed.get("plan_sha256") == launch[4]
               and changed.get("destination_seal_sha256") == receipt["seal_sha256"]
               and changed.get("route_cutover_validated") is False and changed.get("new_writer_validated") is False,
               ("activation response exceeded or disagreed with fixture evidence", changed))
    active_control = json.loads(control.read_bytes())
    marker = active_control.pop(MARKER_FIELD, None)
    fx.require(isinstance(marker, dict) and active_control == json.loads(old_bytes),
               "native marker missing or changed old ledger bits")
    fx.require(marker == dict(
        version=1, state="activated_fixture", plan_sha256=launch[4],
        source_session_id=sid, source_generation=active_control["generation"],
        source_revision=snapshot["revision"], source_content_sha256=snapshot["content_sha256"],
        source_typed_records_sha256=base_plan["source_typed_records_sha256"],
        destination_scope=receipt["scope"], destination_log_id=receipt["log_id"],
        destination_incarnation=receipt["incarnation"],
        destination_seal_sha256=receipt["seal_sha256"], destination_receipt_sha256=receipt_sha,
    ), ("wrong facts in committed native marker", marker))
    fx.require(activated_sha != original_control, "no native marker publication")
    fx.require(prove_guard_released(slot, short) == source_lock, "source lock inode replaced")
    fx.unchanged(slot, stable)
    old_rejected = old_after_switch(worker, area, backend, short, saved, args, log)

    replay = run_supervisor(native, area, candidate, launch, log, ok=True)
    fx.require(replay.get("outcome") == "already_activated" and fx.sha(control) == activated_sha,
               ("exact activation retry did not reconcile the same marker", replay))
    fx.require({k: v for k, v in replay.items() if k != "outcome"} ==
               {k: v for k, v in changed.items() if k != "outcome"}, "replay receipt drift")
    fx.require(source_inventory(slot, backend, stable) == final_files, "source files changed after publication")
    verify_candidate_unchanged(candidate, stage_sha, receipt_sha)
    old_in_separate_rollback_tree(worker, case, slot, backend, short, stable, old_bytes,
                                  donor_control.name, saved, log)
    fx.unchanged(slot, stable)
    fx.require(fx.sha(control) == activated_sha and fx.sha(donor_control) == original_control,
               "activated or donor ledger changed outside native publication")
    fx.require(fx.get_donor(donor_root, backend) == (donor, donor_control, stable),
               "original source seal drift")
    return dict(
        backend=backend, held_old_tokens_rejected_native=evidence,
        new_typed_marker_written=True, new_typed_marker_sha256=activated_sha,
        foreground_native_install=changed, same_request_reconciled=replay,
        legacy_actor_rejected_after_unlock=old_rejected,
        source_both_revisions=snapshot["revision"], source_content_sha256=snapshot["content_sha256"],
        journal_image_metadata_byte_seal=stable, prepared_stage_sha256=stage_sha,
        prepared_receipt_sha256=receipt_sha,
        separate_old_control_rollback_copy_opened=True,
        runtime_route_cutover_exercised=False, new_runtime_writer_exercised=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("worker", "native", "donor", "staged"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--native-sha256", required=True)
    p.add_argument("--approved-run-synthetic", action="store_true")
    a = p.parse_args()
    fx.require(a.approved_run_synthetic, "execute only after reviewer approves this synthetic run")
    base = Path(__file__).resolve().parent
    for name in ("worker", "native", "donor", "staged"):
        value = getattr(a, name)
        fx.require(value.is_absolute() and value.resolve(strict=True) == value,
                   ("canonical input path required", name))
        fx.require(not value.is_relative_to(base) and not base.is_relative_to(value),
                   "inputs must not be test outputs")
    fx.require(fx.sha(a.worker, 96 << 20) == fx.WORKER_SHA, "wrong exact old worker SHA")
    fx.require(fx.sha(a.native, 96 << 20) == a.native_sha256, "wrong verified native supervisor SHA")
    fx.require(shutil.disk_usage(base).free > 2**31 + 32 * 2**20 and
               shutil.disk_usage("/tmp").free > 562036736, "disk headroom")
    out = Path(tempfile.mkdtemp(prefix="native-fence-run.", dir=base))
    with (out / "trace.ndjson").open("xb") as log:
        results = [probe_backend(a.worker, a.native, a.donor, a.staged, out, b, log)
                   for b in ("jsonl", "sqlite")]
    report = dict(exact_old_worker_sha256=fx.WORKER_SHA, exact_native_supervisor_sha256=a.native_sha256,
                  synthetic_only=True, both_formats=results)
    fx.write_new(out / "summary.json", fx.encoded(report) + b"\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
