#!/usr/bin/env python3
"""Reopen real selected-Workflow terminal images in a distinct, read-only native Core fixture."""
import argparse
import os
from pathlib import Path

import compare_projection as prior_oracle
import compare_reopen as fresh_oracle
import run_reopen as reader
import verify_selected_replacement as sql_oracle
from cold_oracle import load
from lease_witness import canonical
from loopback_probe import must
from run_replacement import dump, inputs, PROJECTION_SHA, WORKER_SHA
from sqlite_passive_snapshot import sha

ORIGIN_CASE = ("app_server::http::tests::migrated_text::socket::paired_process::workflow_replace::"
               "workflow_publishes_confirmed_compaction_through_modules")
ROUTE = dict(route="/send", workflow_calls=1, verified_readback=True)
READER_SOURCE_SHA = "c5dd7617044dc4cecb8fbc3099590f118cab4fd6ebd6e9cd5b19bbe3d45dd86d"


def origin_receipts(a, expected):
    root = a.prior
    c = expected["cohort"]
    cases = [p for p in root.iterdir() if p.name.startswith(c+"-")]
    must(len(cases) == 1, "ambiguous original cohort")
    case = cases[0]
    canonical(case, directory=True)
    route = case/"artifacts/workflow-replacement-route.json"
    log = case/"private-native.log"
    canonical(route, cap=4096)
    canonical(log, cap=65536)
    recorded = load(route)
    must(sha(route) == "300001baea4d8d928e5301afe1552aede128f87977a282f5c415081c69047dc1" and
         recorded == expected["native_route"] == ROUTE and
         type(recorded["workflow_calls"]) is int and recorded["verified_readback"] is True and
         expected["nonempty_wal_included"] is True and expected["closed_wal_bytes"] > 0,
         "expected one observed native Workflow send/readback with committed WAL")
    lines = log.read_text().splitlines()
    must(lines.count("running 1 test") == 1 and lines.count("test "+ORIGIN_CASE+" ... ok") == 1 and
         sum(s.startswith("test result: ok. 1 passed; 0 failed; 0 ignored;") for s in lines) == 1,
         "original Workflow fixture did not run exactly once")
    preflight = argparse.Namespace(**vars(a), worker_sha=WORKER_SHA)
    _, _, _, birth, seed, exp = inputs(preflight, c)
    db = case/"qa-read-only-snapshot"/birth["scope"]/birth["log_id"]/"conversation.sqlite"
    canonical(db, cap=256 << 10)
    proj = case/"artifacts/replacement-projection.json"
    canonical(proj, cap=2048)
    digest = expected["sql"]["independent_checkpointed_image_sha256"]
    receipt = prior_oracle.compare_projection(db, seed, dict(exp, db_sha256=digest), expected["sql"], proj)
    must(receipt == expected["projection"] and receipt["matched_projection_fields"] == 7,
         "original Workflow process and closed physical state disagree")
    return {route:sha(route), log:sha(log), proj:sha(proj)}


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("core", "worker", "reference", "donor", "prior", "out"):
        p.add_argument("--"+name, required=True, type=Path)
    for name in ("core-sha", "prior-sha", "origin-core-sha"):
        p.add_argument("--"+name, required=True)
    p.add_argument("--preflight-only", action="store_true")
    a = p.parse_args()
    must(all(reader.HEX.fullmatch(h) for h in (a.core_sha, a.prior_sha, a.origin_core_sha)) and
         a.core_sha != a.origin_core_sha, "require pinned distinct Core fixtures and exact origin index")
    for module, digest in ((reader, READER_SOURCE_SHA), (prior_oracle, PROJECTION_SHA), (fresh_oracle, reader.REOPEN_ORACLE_SHA),
                           (sql_oracle, reader.ORACLE_SHA)):
        must(sha(Path(module.__file__).resolve()) == digest, "incorrect verifier source")
    canonical(a.prior, directory=True)
    canonical(a.out, directory=True)
    must(a.out.stat().st_uid == os.getuid() and not a.out.stat().st_mode & 0o077 and
         not list(a.out.iterdir()), "expected fresh private output")
    old_index = a.prior/"index.json"
    canonical(old_index, cap=65536)
    must(sha(old_index) == a.prior_sha, "incorrect original Workflow index")
    old = load(old_index)
    must(old["format"] == "pr11z-selected-workflow-terminal-replacement/v1" and
         old["exact_native_case"] == ORIGIN_CASE and old["core_sha256"] == a.origin_core_sha and
         old["native_modules_worker_sha256"] == reader.WORKER_SHA and old["fixture_only"] is True and
         old["previously_sealed_synthetic_carriers"] is True and old["full_ordinary_chat_cutover_tested"] is False and
         old["installed_application_tested"] is False and
         [r["cohort"] for r in old["results"]] == list(reader.COHORTS),
         "origin must be the selected real Workflow /send fixture with both synthetic cohorts")
    receipt_pins = {old_index:a.prior_sha}
    for row in old["results"]:
        receipt_pins.update(origin_receipts(a, row))
    results = [reader.cohort(a, row, fresh_oracle.compare_reopen) for row in old["results"]]
    must(all(sha(p) == h for p,h in receipt_pins.items()), "origin evidence changed")
    if a.preflight_only:
        print("Both original Workflow cohorts verified; no read fixture run.")
        return
    dump(a.out/"index.json", dict(format="pr11ab-workflow-fresh-core-reopen/v1", core_sha256=a.core_sha,
         origin_core_sha256=a.origin_core_sha, prior_workflow_compaction_manifest_sha256=a.prior_sha,
         exact_native_case=reader.CASE, origin_native_case=ORIGIN_CASE, results=results,
         installed_application_tested=False, ordinary_http_model_tool_workflow_tested=False))
    print("index.json", sha(a.out/"index.json"))


if __name__ == "__main__":
    main()
