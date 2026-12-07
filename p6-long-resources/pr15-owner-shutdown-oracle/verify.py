"""Strict shutdown contract, reusing the exact already-published two-owner native fixture."""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
import uuid

sys.dont_write_bytecode = True
FIXTURE = {
    "worker.py": "ba8308ef8984893695d72786bea97c83ca7508ba4ae593ce591946c5093ab77b",
    "verify.py": "71506927b7e8eaab5b3248085f11a0a903b0aa7bac1c1b0b0ee9238d594d51d7",
    "child_exec.py": "0479a7c7cb175367a7da9f6ae45a283d86066f70066648653868d2c75554b0c6",
}
BUDGET = 5.0


def require(ok):
    if not ok:
        # Never relay arbitrary file content, subprocess diagnostics, tokens, IDs or paths.
        raise ValueError("invalid input or fixture observation")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def gate(args):
    fixture = args.fixture.resolve(strict=True)
    require(all(digest(fixture / k) == v for k, v in FIXTURE.items()))
    spec = importlib.util.spec_from_file_location("verified_owner_fixture", fixture / "verify.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    require(re.fullmatch(r"[a-f0-9]{40}", args.tree) and re.fullmatch(r"[a-f0-9]{64}", args.elf))
    r = json.loads(args.receipt.read_text())
    require((r["tree"], r["elf_sha256"], r["bytes"]) == (args.tree, args.elf, args.cli.stat().st_size))
    require(digest(args.cli) == args.elf)
    m.TREE = args.tree
    m.PINS = {**m.PINS, "cli": args.elf}  # worker/helper/reference/storage are never unpinned
    prev = m.owner
    checks = {}
    summaries = {}
    ids = set()
    with tempfile.TemporaryDirectory(dir=args.scratch.resolve(strict=True), prefix="gate-fixture-") as d:
        if args.action == "explicit-interrupt":
            # Only the positive control admits the real ordinary interrupt command. Same leaf body/policy.
            m.HERE = Path(d)
            shutil.copyfile(fixture / "child_exec.py", m.HERE / "child_exec.py")
            (m.HERE / "worker.py").write_text(
                "import runpy\n"
                f"n = runpy.run_path({str(fixture / 'worker.py')!r})\n"
                'n["CALLS"]["fixture interrupt"] = ("interrupt_agent", {"target": "/root/peer"})\n'
                'n["run_component"](n["init"], n["invoke"])\n'
            )

        @contextlib.contextmanager
        def observe(files, top):
            with prev(files, top) as (wd, proc, request, send):
                def tracked(route, data):
                    if route != "/shutdown":
                        return request(route, data)
                    if top.name == "a" and args.action == "explicit-interrupt":
                        ack = send("fixture interrupt")
                        require(ack == {"path": "/root/peer", "status": "interrupt_requested"})
                        result = send("fixture wait")
                        one, = result["agents"]
                        require(result["timed_out"] is False and one["path"] == "/root/peer"
                                and one["status"] == "cancelled")
                    begin = time.monotonic()
                    reply = request(route, data)
                    # ACK + normal owner exit must both fit in ONE budget. Existing pidfd checks
                    # independently bound post-exit disposal of the real child and workflow worker.
                    valid = proc.wait(timeout=max(.001, BUDGET - (time.monotonic() - begin))) == 0
                    checks[top.name + "_shutdown_ack_exit_bounded"] = valid and time.monotonic() - begin <= BUDGET
                    return reply
                yield wd, proc, tracked, send
                # Owners have exited; log is final. Only emit counts/bools, never actual IDs.
                path = top / "owner.jsonl"
                starts = m.events(path, "SubagentStarted")
                ends = m.events(path, "SubagentFinished")
                require(len(starts) == 1 and starts[0]["role"] == "alpha")
                ident = str(uuid.UUID(starts[0]["child_thread_id"]))
                require(ident not in ids)
                ids.add(ident)
                status = "cancelled" if top.name == "a" else "completed"
                matched = [x for x in ends if x.get("child_thread_id") == ident and
                           x.get("role") == "alpha" and x.get("status") == status]
                summaries[top.name] = {"all_ends": len(ends), "expected_matched": len(matched)}
                checks[top.name + "_exact_terminal"] = len(ends) == len(matched) == 1
        m.owner = observe
        base = m.verify(args)
    require(set(summaries) == {"a", "b"} and len(ids) == 2)
    checks.update({
        "a_shutdown_ack_exit_bounded": checks.get("a_shutdown_ack_exit_bounded", False),
        "b_shutdown_ack_exit_bounded": checks.get("b_shutdown_ack_exit_bounded", False),
        "a_child_and_worker_exited_before_cleanup": all(base["a_exit_within_1400ms_poll_per_child"].values()),
        "a_workflow_cooperatively_cancelled": base["a_cooperative_cancel_observed_before_fixture_cleanup"],
        "a_no_normal_result_before_cleanup": not base["a_regular_completion_before_cleanup"],
        "b_remained_live_then_completed_normally": base["b_alive_and_running_during_a_shutdown"] and
                                                  base["b_regular_completion_after_release"],
    })
    passed = all(checks.values())
    return {"action": args.action, "tree": args.tree, "elf_sha256": args.elf, "checks": checks,
            "parent_event_log": summaries, "result": "GREEN" if passed else "RED"}, 0 if passed else 3


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("fixture", "cli", "reference", "storage", "core-source", "scratch", "receipt"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--elf", required=True)
    p.add_argument("--action", choices=("owner-shutdown", "explicit-interrupt"), default="owner-shutdown")
    a = p.parse_args()
    try:
        # Pinned base verifier prints private subprocess diagnostics on infrastructure exceptions.
        with contextlib.redirect_stderr(io.StringIO()):
            record, rc = gate(a)
    except Exception as error:
        # No traceback: legacy fixture assertions may include full replies or scratch paths.
        record, rc = {"result": "ERROR", "kind": type(error).__name__}, 2
    print(json.dumps(record, sort_keys=True, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main())
