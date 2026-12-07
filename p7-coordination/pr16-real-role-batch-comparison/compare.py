"""Compare only the observable invariants of the two pinned width-three runs."""
import argparse
import json
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("before", type=Path)
p.add_argument("after", type=Path)
p.add_argument("--output", type=Path, required=True)
a = p.parse_args()
before, after = (json.loads(x.read_text(encoding="utf-8")) for x in (a.before, a.after))


def check(condition, label):
    if not condition:
        raise SystemExit(label)


check(before["core_tree"] == "fb1c0d1c23b1238c24bfe2ae16fee1db1c912157"
      and after["core_tree"] == "a5f1f98b288a5a7952c330a6cddf1a0e13a79642", "wrong Core trees")
check(before["input_sha256"]["cli"] == "cb0bbf0cdbb5e4160d22cd94047adba8e3714d01fd5137b7e035355f8965fd69"
      and after["input_sha256"]["cli"] == "f56c44addbb04436c121e512c29850090396a85a6ccaf2b386595a4c86b0c7d5",
      "wrong CLI binaries")
for key in ("storage", "reference", "helper"):
    check(before["input_sha256"][key] == after["input_sha256"][key], f"input changed: {key}")
check(before["actual_task_batch_width"] == after["actual_task_batch_width"] == 3,
      "not a real width-three batch")
check(before["workflow_sha256"] == after["workflow_sha256"], "fixture code changed")
invariants = {}
for case in ("eligible", "mixed"):
    expected = {
        "summary": "A=3,B=7,C=11",
        "roles": ["safe", "safe" if case == "eligible" else "writer_dummy", "safe"],
        "all_three_at_A_latch": case == "eligible",
        "three_distinct_Cores": True,
        "ordered_correlated_results": True,
        "independent_policy_evaluations": 3,
    }
    for proof in (before, after):
        check({k: proof["cases"][case][k] for k in expected} == expected, f"changed {case}")
        entry, finish, release = (proof["cases"][case][k] for k in (
            "entry_ns_relative", "finish_ns_relative", "A_release_ns_relative"))
        order = (max(entry.values()) < release < min(finish.values()) if case == "eligible"
                 else finish["A"] < entry["B"] and finish["B"] < entry["C"])
        check(order, f"latch/serial predicate failed: {case}")
    invariants[case] = expected
data = {
    "before_core_tree": before["core_tree"], "after_core_tree": after["core_tree"],
    "workflow_sha256": before["workflow_sha256"], "actual_task_batch_width": 3,
    "behavior_invariants_equal": True, "considered_timings_or_random_entry_order": False,
    "cases": invariants,
}
text = json.dumps(data, indent=2) + "\n"
a.output.write_text(text, encoding="utf-8")
print(text, end="")
