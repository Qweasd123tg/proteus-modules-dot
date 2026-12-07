#!/usr/bin/env python3
"""Standalone role-choice experiment for the exact headless Core and storage pair."""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT_SUMMARY = "A=3,B=7; gate=denied"
BASE_TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINNED = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "helper": "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def module_component(worker, slot, module_id):
    return {"command": sys.executable, "args": ["-B", str(worker)],
            "exports": {slot: {module_id: {}}}}


def config(worker, cli, reference, storage, selected, cfg, roles):
    return {
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "modules": {"workflow": selected, "policy": "choice_gate", "session_storage": "jsonl"},
        "components": {
            "probe": module_component(worker, "workflow", selected),
            "gate": module_component(worker, "policy", "choice_gate"),
            "test-model": {"command": str(reference), "exports": {"model": {"fake": {}}}},
            "test-storage": {"command": str(storage), "exports": {"session_storage": {"jsonl": {}}}},
        },
        "module_config": {"model": {"fake": {"implementation": "fake"}},
                          "workflow": {selected: cfg}},
        "agent_control": {"binary": str(cli), "max_depth": 2, "max_idle_processes": 0,
                          "surface": "task", "roles": roles},
    }


def write_json(path, content):
    path.write_text(json.dumps(content, sort_keys=True), encoding="utf-8")


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def launch(cli, config_path, workspace):
    env = {key: str(workspace) for key in (
        "HOME", "TMPDIR", "PROTEUS_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
        "XDG_STATE_HOME", "XDG_DATA_HOME",
    )}
    env.update(PATH="/usr/bin:/bin", LANG="C")
    return subprocess.run(
        [str(cli), "--config", str(config_path), "--cwd", str(workspace),
         "--new-session", "run closed role choice"],
        cwd=workspace, env=env, stdin=subprocess.DEVNULL, capture_output=True,
        encoding="utf-8", errors="replace", timeout=45,
    )


def verify():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cli", "storage", "reference", "core-source", "scratch"):
        parser.add_argument(f"--{name}", required=True, type=pathlib.Path)
    args = parser.parse_args()
    cli, storage, reference = (getattr(args, x).resolve(strict=True)
                               for x in ("cli", "storage", "reference"))
    helper = args.core_source / "examples/modules/component_runtime.py"
    pins = {"cli": cli, "storage": storage, "reference": reference, "helper": helper}
    for name, path in pins.items():
        check(digest(path) == PINNED[name], f"wrong {name} input for {BASE_TREE}")

    with tempfile.TemporaryDirectory(prefix="proteus-role-choice-",
                                     dir=args.scratch.resolve(strict=True)) as scratch:
        top = pathlib.Path(scratch)
        worker = top / "role_choice_worker.py"
        shutil.copyfile(HERE / worker.name, worker)
        shutil.copyfile(helper, top / helper.name)
        counter = top / "child_exec.py"
        shutil.copyfile(HERE / counter.name, counter)
        counter.chmod(0o700)
        (top / "core.path").write_text(str(cli))
        roles = []
        for label in ("alpha", "bravo"):
            path = top / f"{label}.json"
            write_json(path, config(worker, counter, reference, storage,
                                    "leaf", {"label": label}, []))
            roles.append({"name": label, "description": "closed synthetic role",
                          "config": str(path), "timeout_ms": 20000})
        fixed_inputs = {path: digest(path) for path in (
            *pins.values(), counter, top / "core.path", worker, top / helper.name, top / "alpha.json", top / "bravo.json",
        )}
        driver = top / "driver.json"
        verified = {}
        parent = config(worker, counter, reference, storage, "choice", {"strategy": None}, roles)
        fixed_parent = json.dumps(parent, sort_keys=True)
        for selected, expected in (("align", ("alpha", "bravo")), ("swap", ("bravo", "alpha"))):
            workspace = top / selected
            workspace.mkdir(mode=0o700)
            parent["module_config"]["workflow"]["choice"]["strategy"] = selected
            write_json(driver, parent)
            parent["module_config"]["workflow"]["choice"]["strategy"] = None
            check(json.dumps(parent, sort_keys=True) == fixed_parent, "parent config drifted")
            attempts = top / "attempts.jsonl"
            attempts.write_text("")
            result = launch(cli, driver, workspace)
            check(result.returncode == 0 and ROOT_SUMMARY in result.stdout,
                  f"{selected}: {result.returncode}: {result.stdout[-2000:]} {result.stderr[-2000:]}")
            leaves = rows(workspace / "fixture-leaf.jsonl")
            check([(row["task"], row["label"]) for row in leaves]
                  == list(zip(("A", "B"), expected)), f"{selected}: leaf entry differs: {leaves!r}")
            pids = {row["core_pid"] for row in leaves}
            check(len(pids) == 2 and all(type(pid) is int and pid > 1 for pid in pids),
                  f"{selected}: two independently launched Core children required")
            launches = rows(attempts)
            check(launches == [{"label": leaf["label"], "pid": leaf["core_pid"]} for leaf in leaves],
                  "must have exactly two launched binaries, same PIDs as actual leaf entries")
            callback_rows = rows(workspace / "callbacks.jsonl")
            from collections import Counter
            callback_counts = dict(Counter(x["method"] for x in callback_rows))
            check(callback_counts == {"host.tools.execute_batch": 3, "host.events.emit": 3},
                  f"unexpected Workflow host callbacks: {callback_counts}")
            expected_checks = [
                {"task": item, "role": role, "allow": item != "never-run", "grants": []}
                for item, role in zip(("A", "B", "never-run"), (*expected, "alpha"))
            ]
            check(rows(workspace / "fixture-gate.jsonl") == expected_checks,
                  f"{selected}: host permission inputs/outcomes differed")
            check(all(digest(path) == sha for path, sha in fixed_inputs.items()),
                  "worker, role files, or pinned artifacts changed")
            verified[selected] = {"summary": ROOT_SUMMARY,
                                  "assignments": [(row["task"], row["label"]) for row in leaves],
                                  "completed_fresh_children": len(leaves), "child_exec_attempts":len(launches),
                                  "child_pids_match_leaf_recorders":True, "policy_rows":expected_checks,
                                  "workflow_callbacks_including_children":callback_counts,
                                  "host_denied_controls": 1}
        return {"core_tree": BASE_TREE, "input_sha256": PINNED,
                "workflow_sha256": digest(worker), "cases": verified}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
