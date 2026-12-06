#!/usr/bin/env python3
"""Read two proven PR11w checkpoints in two fresh PR11x native Core test processes."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from cold_oracle import load
from lease_witness import canonical, stable
from loopback_probe import must
from run_pair import raw_closed_fingerprints, stop
from run_replacement import inputs, dump, ORACLE_SHA, WORKER_SHA
from sqlite_passive_snapshot import sha
from verify_committed_http_db import uid
from verify_restart_chain import snapshot
from verify_selected_replacement import verify

CASE = ("app_server::http::tests::migrated_text::socket::paired_process::replace_reopen::"
        "fresh_selected_core_reads_cold_replacement_without_writes")
PREFIX = "PROTEUS_TEST_MIGRATED_TEXT_"
RECEIPT = "fresh-replacement-core.json"
REOPEN_ORACLE_SHA = "a3bf630487f01338426620ab25fa06aaaf5331a42628e10d17cf7338505a7b5f"
COHORTS = ("jsonl", "sqlite")
HEX = re.compile(r"[0-9a-f]{64}\Z")


def readonly_copy(root, prior, expected_sha, physical_rows):
    canonical(prior, cap=256 << 10)
    root.mkdir(mode=0o700, parents=True)
    p = root/prior.name
    with p.open("xb") as out, prior.open("rb") as src:
        shutil.copyfileobj(src, out)
    must(stable(prior.stat()) != stable(p.stat()) and list(root.iterdir()) == [p] and
         sha(p) == sha(prior) == expected_sha, "require a fresh exact separate private SQLite copy")
    # The exact ordinary native observation API opens READ_ONLY without URI
    # immutable=1. A previously checkpointed WAL-mode image would still need
    # support sidecars, so change only SQLite journal mode on this expendable
    # copy before sealing it. Never connect read-write to the pinned prior.
    with closing(sqlite3.connect(p.as_uri()+"?mode=rw", uri=True, timeout=1)) as con:
        con.execute("PRAGMA trusted_schema=OFF")
        must(con.execute("PRAGMA journal_mode=DELETE").fetchall() == [("delete",)],
             "independent read carrier could not be normalized to DELETE journal mode")
    p.chmod(0o400)
    with p.open("rb") as f:
        head = f.read(20)
    must(head[:16] == b"SQLite format 3\0" and head[18:20] == b"\x01\x01" and
         list(root.iterdir()) == [p] and snapshot(p)[1:] == physical_rows and sha(prior) == expected_sha,
         "read copy changed row schema or any physical record, or created a sidecar")
    return p


def native_argv(a, desc, deps, birth, case, mount, db_hash, opened_id):
    cmd = ["/usr/bin/bwrap", "--die-with-parent",
           "--dev", "/dev", "--proc", "/proc", "--ro-bind", "/usr", "/usr",
           "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
           "--ro-bind", str(a.core), "/runner/core-libtest",
           "--ro-bind", str(a.reference), "/runner/reference-worker",
           "--ro-bind", str(desc), "/runner/trusted-descriptor.json",
           "--ro-bind", str(mount), "/runner/committed",
           "--bind", str(case/"artifacts"), "/artifacts",
           "--tmpfs", "/tmp", "--chdir", "/artifacts", "--clearenv"]
    env = {
        "PATH": "/usr/bin", "HOME": "/tmp", "TMPDIR": "/tmp", "RUST_BACKTRACE": "0",
        "PROTEUS_TEST_REFERENCE_MODULE": "/runner/reference-worker",
        "PROTEUS_TEST_SESSION_STORAGE_MODULE": "/unavailable/old-worker",
        PREFIX+"DESCRIPTOR": "/runner/trusted-descriptor.json",
        PREFIX+"ARTIFACT_DIR": "/artifacts",
        PREFIX+"SEED_SHA256": birth["canonical_seed_sha256"],
        PREFIX+"REPLACEMENT_ROOT": "/runner/committed",
        PREFIX+"REPLACEMENT_DB_SHA256": db_hash,
        PREFIX+"REPLACEMENT_OPENED_ID": opened_id,
    }
    for k, v in env.items():
        cmd += ["--setenv", k, v]
    for path in (deps["marker"], deps["verifier"], deps["stage"].parent):
        cmd += ["--ro-bind", str(path), str(path)]
    return cmd + ["--", "/runner/core-libtest", "--ignored", "--exact", CASE,
                  "--test-threads=1", "--nocapture"]


def cohort(a, expected_row, execute_compare):
    c = expected_row["cohort"]
    prior_cases = [p for p in a.prior.iterdir() if p.name.startswith(c+"-")]
    must(len(prior_cases) == 1, "require one exact PR11w completed case for this old format")
    prior_case = prior_cases[0]
    canonical(prior_case, directory=True)
    must(load(prior_case/"result.json") == expected_row and
         all(expected_row[k] is True for k in ("source_unchanged", "independent_postclose_copy",
             "exact_live_writer_and_exclusive_lease_observed", "observed_real_worker_exit_and_lease_release",
             "original_image_and_sidecars_unchanged")) and expected_row["native_test_count"] == 1,
         "not the exact PR11w verified real writer result row")

    a_inputs = argparse.Namespace(**vars(a))
    a_inputs.worker_sha = WORKER_SHA
    desc, deps, pins, birth, seed, exp = inputs(a_inputs, c)
    # The checkpoint, not the writer's former destination or the WAL input copy.
    slot = Path(birth["scope"])/birth["log_id"]
    prior_snap = prior_case/"qa-read-only-snapshot"/slot/"conversation.sqlite"
    want = expected_row["sql"]["independent_checkpointed_image_sha256"]
    canonical(prior_snap, cap=256 << 10)
    must(raw_closed_fingerprints(prior_snap) == {"main": {"bytes":prior_snap.stat().st_size,"sha256":want}},
         "wrong pinned PR11w checkpoint or unexpected sidecars")
    must(exp == load(prior_case/"expected-before.json") and
         sha(prior_case/"expected-before.json") == expected_row["input_expectations_sha256"] and
         dict(exp, db_sha256=want) == load(prior_case/"expected.json"),
         "literal and seed expectations must match observations made before commitment")
    expected = dict(exp, db_sha256=want)
    rows = seed["conversation"]["messages"]
    physical = verify(prior_snap, rows, expected)
    must(physical == expected_row["sql"], "PR11w cold proof changed before reopening")
    prior_physical = snapshot(prior_snap)
    snap_sha, _, opens, terminals, facts = prior_physical
    must(snap_sha == want and len(opens) == len(terminals) == 1 and not facts,
         "prior input not the one-open one-terminal no-facts case")
    opened_id = opens[0][1]
    uid(opened_id)
    if a.preflight_only:
        return dict(cohort=c, pinned_checkpoint_sha256=want, native_test_run=False)

    case = Path(tempfile.mkdtemp(prefix=c+"-", dir=a.out))
    art = case/"artifacts"; art.mkdir(mode=0o700)
    mount = case/"readonly-cold"
    db = readonly_copy(mount/slot, prior_snap, want, prior_physical[1:])
    raw = raw_closed_fingerprints(db)
    original_raw = raw_closed_fingerprints(prior_snap)
    read_sha = raw["main"]["sha256"]
    read_expected = dict(expected, db_sha256=read_sha)
    read_proof = dict(physical, independent_checkpointed_image_sha256=read_sha)
    must(set(raw) == {"main"} and verify(db, rows, read_expected) == read_proof,
         "independent normalized read image differs from pinned prior selected proof")
    frozen_inputs = {**pins, prior_case/"result.json":sha(prior_case/"result.json"),
        prior_case/"expected.json":sha(prior_case/"expected.json"), prior_snap:want,
        a.prior/"index.json":a.prior_sha}
    cmd = native_argv(a, desc, deps, birth, case, mount, read_sha, opened_id)
    log = case/"private-native.log"
    with log.open("xb") as output:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=output,
                                stderr=output, start_new_session=True)
        try:
            must(proc.wait(timeout=18) == 0, "fresh native fixture failed; inspect private native log")
        finally:
            stop(proc)
    log_text = log.read_text()
    must("1 passed; 0 failed" in log_text and CASE in log_text,
         "fresh native libtest did not execute exactly one selected fixture")
    must({p.name for p in art.iterdir()} == {RECEIPT},
         "fresh process wrote unexpected files in private artifact directory")
    proof_file = art/RECEIPT
    canonical(proof_file, cap=4096)
    must(raw_closed_fingerprints(db) == raw and raw_closed_fingerprints(prior_snap) == original_raw,
         "database or sidecars changed")
    must(verify(db, rows, read_expected) == read_proof and snapshot(db)[1:] == prior_physical[1:],
         "independent cold projection differs after fresh read")
    result = execute_compare(db, seed, read_expected, read_proof, proof_file)
    must(raw_closed_fingerprints(db) == raw and all(sha(p)==h for p,h in frozen_inputs.items()),
         "fresh proof altered pinned input")
    out = dict(cohort=c, native_test_count=1, independent_fresh_libtest_process=True,
               readonly_checkpoint_mount=True, original_image_and_sidecars_unchanged=True,
               same_independent_sql_proof=True, exact_physical_rows_unchanged_between_images=True,
               readonly_image_journal_mode="delete", modules_writer_not_mounted_or_configured=True,
               prior_closed_wal_bytes=expected_row["closed_wal_bytes"], input_checkpoint_sha256=want,
               mounted_read_image_sha256=read_sha,
               fresh_native_receipt_sha256=sha(proof_file), comparison=result)
    dump(case/"result.json", out)
    return out


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("core", "worker", "reference", "donor", "prior", "out"):
        p.add_argument("--"+name, required=True, type=Path)
    p.add_argument("--core-sha", required=True)
    p.add_argument("--prior-sha", required=True)
    p.add_argument("--preflight-only", action="store_true")
    a = p.parse_args()
    must(HEX.fullmatch(a.core_sha) and HEX.fullmatch(a.prior_sha), "require both explicit SHA pins")
    canonical(a.prior, directory=True)
    canonical(a.out, directory=True)
    must(a.out.stat().st_uid == os.getuid() and not a.out.stat().st_mode&0o077 and
         not list(a.out.iterdir()), "require an empty private output directory")
    old_index = a.prior/"index.json"
    canonical(old_index, cap=65536)
    must(sha(old_index) == a.prior_sha, "wrong preceding successful PR11w manifest")
    old = load(old_index)
    must(old["format"] == "pr11w-paired-orderly-replacement/v1" and old["native_modules_worker_sha256"] == WORKER_SHA and
         old["core_sha256"] != a.core_sha and old["installed_application_tested"] is False and
         old["ordinary_chat_or_http_tested"] is False and [r["cohort"] for r in old["results"]] == list(COHORTS),
         "use a newly compiled fresh reader and prior verified two-cohort fixture, not a live runtime")
    must(sha(Path(sys.modules["verify_selected_replacement"].__file__).resolve()) == ORACLE_SHA,
         "unrecognized previous physical oracle")
    compare = None
    if not a.preflight_only:
        from compare_reopen import compare_reopen
        must(sha(Path(sys.modules["compare_reopen"].__file__).resolve()) == REOPEN_ORACLE_SHA,
             "unrecognized fresh comparison oracle")
        compare = compare_reopen
    results = [cohort(a, r, compare) for r in old["results"]]
    if a.preflight_only:
        for r in results:
            print(r["cohort"], "exact old checkpoint and pins verified; fresh test not run")
        return
    dump(a.out/"index.json", dict(format="pr11x-paired-fresh-core-reopen/v1", core_sha256=a.core_sha,
        prior_pr11w_manifest_sha256=a.prior_sha, results=results, installed_application_tested=False,
        ordinary_http_model_tool_workflow_tested=False))
    print("index.json", sha(a.out/"index.json"))


if __name__ == "__main__":
    main()
