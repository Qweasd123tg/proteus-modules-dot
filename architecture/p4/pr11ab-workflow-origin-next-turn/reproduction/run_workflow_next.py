#!/usr/bin/env python3
"""Join a verified Workflow-origin replacement to its fresh Core receipt and next synthetic model turn."""
import argparse
from pathlib import Path
import os
import sys

from cold_oracle import load
from lease_witness import canonical
from loopback_probe import must
from run_next import (CASE, COHORTS, HEX, NEXT_ORACLE_SHA, OLD_CASE, ORACLE_SHA,
                      REOPEN_ORACLE_SHA, WORKER_SHA, dump, find_case, one)
from sqlite_passive_snapshot import sha

WORKFLOW_CASE = ("app_server::http::tests::migrated_text::socket::paired_process::workflow_replace::"
                 "workflow_publishes_confirmed_compaction_through_modules")
NEXT_DRIVER_SHA = "46ca31afbc9c4958fda1562d4bc01e410c0efbc7878d1b850681597d31a99c9c"
REOPEN_DRIVER_SHA = "c5dd7617044dc4cecb8fbc3099590f118cab4fd6ebd6e9cd5b19bbe3d45dd86d"


def exact_outcome(directory, test_name):
    log = directory / "private-native.log"
    canonical(log, cap=65536)
    lines = log.read_text(encoding="utf-8").splitlines()
    must(lines.count("running 1 test") == 1
         and lines.count("test " + test_name + " ... ok") == 1
         and sum(line.startswith("test result:") for line in lines) == 1
         and any(line.startswith("test result: ok. 1 passed; 0 failed;") for line in lines),
         "prior native case did not complete exactly once")


def anchors(a):
    for path, expected in ((a.origin/"index.json", a.origin_sha),
                           (a.predecessor/"index.json", a.predecessor_sha)):
        canonical(path, cap=65536)
        must(sha(path) == expected, "incorrect exact evidence root")
    z, x = load(a.origin/"index.json"), load(a.predecessor/"index.json")
    expected_binary_pins = (a.origin_core_sha, a.fresh_core_sha, a.core_sha)
    must(len(set(expected_binary_pins)) == 3
         and (z["core_sha256"], x["core_sha256"], a.core_sha) == expected_binary_pins
         and z["format"] == "pr11z-selected-workflow-terminal-replacement/v1"
         and z["exact_native_case"] == WORKFLOW_CASE and z["fixture_only"] is True
         and z["native_modules_worker_sha256"] == WORKER_SHA
         and z["previously_sealed_synthetic_carriers"] is True
         and z["full_ordinary_chat_cutover_tested"] is False
         and z["installed_application_tested"] is False
         and x["format"] == "pr11ab-workflow-fresh-core-reopen/v1"
         and x["prior_workflow_compaction_manifest_sha256"] == a.origin_sha
         and x["installed_application_tested"] is False
         and all([r["cohort"] for r in m["results"]] == list(COHORTS) for m in (z, x)),
         "require pinned Workflow-origin, fresh-read and next-turn lineage; no host-created substitute")
    bound = {a.origin/"index.json": a.origin_sha, a.predecessor/"index.json": a.predecessor_sha}
    for origin, fresh in zip(z["results"], x["results"]):
        zdir = find_case(a.origin, origin)
        xdir = find_case(a.predecessor, fresh)
        routefile = zdir/"artifacts"/"workflow-replacement-route.json"
        canonical(routefile, cap=512)
        route = load(routefile)
        must(route == origin["native_route"] and set(route) == {"route","workflow_calls","verified_readback"}
             and route["route"] == "/send" and type(route["workflow_calls"]) is int
             and route["workflow_calls"] == 1 and route["verified_readback"] is True
             and type(origin["native_test_count"]) is int and origin["native_test_count"] == 1
             and all(origin[k] is True for k in ("source_unchanged", "independent_postclose_copy",
                     "exact_live_writer_and_exclusive_lease_observed", "observed_real_worker_exit_and_lease_release",
                     "original_image_and_sidecars_unchanged", "nonempty_wal_included"))
             and origin["closed_wal_bytes"] == fresh["prior_closed_wal_bytes"] > 0
             and origin["sql"]["independent_checkpointed_image_sha256"] == fresh["input_checkpoint_sha256"],
             "the Workflow owner, persistence evidence or checkpoint link changed")
        exact_outcome(zdir, WORKFLOW_CASE)
        exact_outcome(xdir, OLD_CASE)
        for p in (routefile, zdir/"private-native.log", xdir/"private-native.log"):
            bound[p] = sha(p)
    return z["results"], x["results"], bound


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("core","worker","reference","donor","predecessor","origin","out"):
        parser.add_argument("--"+k, type=Path, required=True)
    for k in ("core","predecessor","origin","origin-core","fresh-core"):
        parser.add_argument("--"+k+"-sha", required=True)
    parser.add_argument("--preflight-only", action="store_true")
    a = parser.parse_args()
    a.worker_sha = WORKER_SHA
    must(all(HEX.fullmatch(h) for h in (a.core_sha, a.predecessor_sha, a.origin_sha,
                                        a.origin_core_sha, a.fresh_core_sha)), "explicit full SHA pins required")
    for directory in (a.predecessor, a.origin, a.out):
        canonical(directory, directory=True)
    must(a.out.stat().st_uid == os.getuid() and not a.out.stat().st_mode & 0o077 and not list(a.out.iterdir()),
         "require empty private output directory")
    for mod, expected in (("run_next", NEXT_DRIVER_SHA), ("run_reopen", REOPEN_DRIVER_SHA),
                          ("verify_selected_replacement", ORACLE_SHA), ("compare_reopen", REOPEN_ORACLE_SHA)):
        must(sha(Path(sys.modules[mod].__file__).resolve()) == expected, "unexpected inherited comparison or native runner")
    compare = None
    if not a.preflight_only:
        from compare_next import compare_next
        must(sha(Path(sys.modules["compare_next"].__file__).resolve()) == NEXT_ORACLE_SHA,
             "unexpected next-turn oracle")
        compare = compare_next
    z, x, roots = anchors(a)
    results = [one(a, origin, fresh, compare) for origin, fresh in zip(z, x)]
    must(all(sha(p) == h for p,h in roots.items()), "original receipt, route, outcome or fresh anchor changed")
    if not a.preflight_only:
        for result in results:
            case = find_case(a.out, result)
            exact_outcome(case, CASE)
        dump(a.out/"index.json", dict(format="pr11ab-workflow-origin-fresh-next-turn/v1",
             core_sha256=a.core_sha, fresh_core_sha256=a.fresh_core_sha, origin_core_sha256=a.origin_core_sha,
             exact_next_case=CASE, exact_reopen_case=OLD_CASE, exact_workflow_case=WORKFLOW_CASE,
             native_modules_worker_sha256=WORKER_SHA, predecessor_sha256=a.predecessor_sha,
             origin_sha256=a.origin_sha, results=results, fixture_only=True,
             real_provider_or_user_session_tested=False, installed_desktop_tested=False))
        print("index.json", sha(a.out/"index.json"))


if __name__ == "__main__":
    main()
