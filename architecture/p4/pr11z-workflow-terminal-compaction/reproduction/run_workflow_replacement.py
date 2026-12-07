#!/usr/bin/env python3
"""Run the exact selected synthetic PR11z /send + Workflow case on each sealed carrier. Never open the original DB with SQLite."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from cold_oracle import load
from compare_projection import compare_projection
from lease_witness import canonical, exited, stable, try_flock
from loopback_probe import must, json_digest
from run_listener import OLD_RAW, REFERENCE, NEW_CASE, lease_owned, pair_argv, pinned
from run_pair import committed_image, raw_closed_fingerprints, secure_marker, atomic_new, stop
from sqlite_passive_snapshot import sha
from usage_oracle import EXPORTS
from verify_selected_replacement import verify, canonical_digest

CASE = "app_server::http::tests::migrated_text::socket::paired_process::workflow_replace::workflow_publishes_confirmed_compaction_through_modules"
LITERALS = dict(input="Продолжим 🌱", assistant="Новая ветка: café", output="Готово ✓")
ORACLE_SHA = "19320e942fd7179b2024cad8921f77e5f0550ccedc9e4da214e60d2dfc65d202"
PROJECTION_SHA = "f3d1fda0983d5cc4b798e6e649e432e335976479effa17be2f8295b760163416"
WORKER_SHA = "5547ec8cc1e22d8c3fd97919f9a1754444a80cd9d68140cbb7c8e4b428fe3835"


def dump(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write("\n")


def inputs(a, cohort):
    src = a.donor/cohort
    dh, sth, rh, sh, bh = OLD_RAW[cohort]
    desc = pinned(src/"descriptor.json", dh)
    seed = load(pinned(src/"canonical-seed.stock-witness.json", sh))
    birth = load(pinned(src/"verified-birth.stock-witness.json", bh))
    d = load(desc)
    must(set(d) == {"marker","stage","receipt","verifier","marker_sha256","verifier_sha256"},
         "unexpected descriptor fields")
    deps = {k: Path(d[k]) for k in ("marker", "stage", "receipt", "verifier")}
    stage = deps["stage"].parent
    must(stage == deps["receipt"].parent and {p.name for p in stage.iterdir()} ==
         {deps["stage"].name, deps["receipt"].name}, "extra files in read-only mount")
    pins = {
        desc: dh, deps["stage"]: sth, deps["receipt"]: rh, src/"canonical-seed.stock-witness.json": sh,
        src/"verified-birth.stock-witness.json": bh, src/"ordered-export.json": EXPORTS[cohort],
        deps["marker"]: d["marker_sha256"], deps["verifier"]: d["verifier_sha256"],
        a.worker: WORKER_SHA, a.core: a.core_sha, a.reference: REFERENCE,
    }
    for p, h in pins.items():
        pinned(p, h)
    must(json_digest(seed) == birth["canonical_seed_sha256"] and
         birth["boundary"] == {"history_revision":2,"session_seq":0}, "wrong old synthetic birth")
    rows = seed["conversation"]["messages"]
    must(len(rows) == 2, "requires two independently known old rows")
    base = {k:birth[k] for k in ("scope","log_id","session_id","generation","base_seal_sha256")}
    base.update(base_history_revision=2, seed_rows_sha256=canonical_digest(rows), **LITERALS)
    return desc, deps, pins, birth, seed, base


def one(a, cohort):
    desc, deps, pins, birth, seed, ea = inputs(a, cohort)
    case = Path(tempfile.mkdtemp(prefix=cohort+"-", dir=a.out))
    art = case/"artifacts"; art.mkdir(mode=0o700)
    dump(case/"expected-before.json", ea)
    db = art/"destination"/birth["scope"]/birth["log_id"]/"conversation.sqlite"
    lock = db.parent.parent/f".{birth['log_id']}.write.lock"
    cmd = pair_argv(a, desc, art, birth, deps)
    pos = cmd.index(NEW_CASE)
    must(pos == len(cmd)-3 and cmd[pos-1] == "--exact" and NEW_CASE not in cmd[:pos], "unexpected PR11t argv")
    cmd[pos] = CASE
    with ExitStack() as stack:
        log = case/"private-native.log"
        out = stack.enter_context(log.open("xb"))
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
        stack.callback(stop, proc)
        ready = art/"replacement-ready"
        end = time.monotonic()+12
        while not ready.is_file() or ready.stat().st_size == 0:
            must(proc.poll() is None and time.monotonic() < end, "native fixture did not reach its commit marker")
            time.sleep(.01)
        must(secure_marker(ready) == b"ready\n", "invalid fixture commit marker")
        fd = os.open(lock, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        stack.callback(os.close, fd)
        pidfd = lease_owned(lock, fd, proc.pid, a.core_sha, a.worker_sha)
        stack.callback(os.close, pidfd)
        atomic_new(art/"replacement-release", b"release\n")
        must(proc.wait(timeout=16) == 0, "native fixture failed during orderly shutdown")
        until = time.monotonic()+3
        while not exited(pidfd):
            must(time.monotonic() < until, "worker did not exit")
            time.sleep(.01)
        must(stable(canonical(lock, cap=64)) == stable(os.fstat(fd)) and try_flock(fd),
             "old lease not released or inode changed")
        report = log.read_text()
        must(re.search(r"(?m)^test " + re.escape(CASE) + r" \.\.\. ok$", report) is not None
             and len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed;", report)) == 1,
             "native harness did not run exactly the PR11z workflow case")
        fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            raw = raw_closed_fingerprints(db)
            cold = committed_image(case, db, raw)
            must(cold != db, "independent snapshot required")
            expected = dict(ea, db_sha256=sha(cold))
            dump(case/"expected.json", expected)
            receipt = verify(cold, seed["conversation"]["messages"], expected)
            projection = compare_projection(cold,seed,expected,receipt,art/"replacement-projection.json")
            route_path = art/"workflow-replacement-route.json"
            must(route_path == route_path.resolve(strict=True) and route_path.is_file()
                 and route_path.stat().st_size <= 512, "missing bounded PR11z native route witness")
            route = load(route_path)
            must(isinstance(route, dict) and set(route) == {"route","workflow_calls","verified_readback"}
                 and route["route"] == "/send" and type(route["workflow_calls"]) is int
                 and route["workflow_calls"] == 1 and route["verified_readback"] is True,
                 "native witness did not observe one selected Workflow call and a verified readback")
            must(raw_closed_fingerprints(db) == raw, "raw DB or sidecar changed")
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    must(all(sha(p) == h for p,h in pins.items()), "pinned old input or binary changed")
    wal = raw.get("-wal", {}).get("bytes", 0)
    result = dict(cohort=cohort, sql=receipt, projection=projection, native_route=route, source_unchanged=True,
                  independent_postclose_copy=True, closed_wal_bytes=wal, nonempty_wal_included=bool(wal),
                  exact_live_writer_and_exclusive_lease_observed=True, native_test_count=1,
                  observed_real_worker_exit_and_lease_release=True, original_image_and_sidecars_unchanged=True,
                  input_expectations_sha256=sha(case/"expected-before.json"))
    dump(case/"result.json", result)
    return result


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("core","worker","reference","donor","out"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--core-sha", required=True)
    p.add_argument("--preflight-only", action="store_true",
        help="pins both synthetic sources/binaries without starting a native test or writing any result")
    a=p.parse_args()
    must(re.fullmatch("[0-9a-f]{64}",a.core_sha), "require exact Core pin")
    a.worker_sha=WORKER_SHA
    must(a.out == a.out.resolve(strict=True) and not a.out.stat().st_mode&0o077 and not list(a.out.iterdir()),
         "require empty private output directory")
    pinned(Path(sys.modules["verify_selected_replacement"].__file__).resolve(), ORACLE_SHA)
    pinned(Path(sys.modules["compare_projection"].__file__).resolve(), PROJECTION_SHA)
    if a.preflight_only:
        for c in ("jsonl", "sqlite"):
            inputs(a, c)
        print("preflight-only: both sealed carriers and pinned binaries verified; no native case or SQLite run")
        return
    results=[one(a, c) for c in ("jsonl","sqlite")]
    must([r["cohort"] for r in results] == ["jsonl", "sqlite"] and
         len({r["input_expectations_sha256"] for r in results}) == 2,
         "expected distinct pinned provenance for both old carriers")
    dump(a.out/"index.json", dict(format="pr11z-selected-workflow-terminal-replacement/v1",
        exact_native_case=CASE, fixture_only=True, previously_sealed_synthetic_carriers=True,
        core_sha256=a.core_sha,native_modules_worker_sha256=WORKER_SHA, results=results,
        full_ordinary_chat_cutover_tested=False, installed_application_tested=False))
    print("index.json", sha(a.out/"index.json"))


if __name__ == "__main__":
    main()
