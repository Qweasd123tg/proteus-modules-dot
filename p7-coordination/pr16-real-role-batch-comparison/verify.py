#!/usr/bin/env python3
"""A real width-three task batch on the exact before or after headless Core."""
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
ROOT_SUMMARY = "A=3,B=7,C=11"
BUILDS = {
    "after": ("a5f1f98b288a5a7952c330a6cddf1a0e13a79642",
              "f56c44addbb04436c121e512c29850090396a85a6ccaf2b386595a4c86b0c7d5"),
    "before": ("fb1c0d1c23b1238c24bfe2ae16fee1db1c912157",
               "cb0bbf0cdbb5e4160d22cd94047adba8e3714d01fd5137b7e035355f8965fd69"),
}
PINNED = {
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
                          "surface": "task", "max_parallel": 3, "roles": roles},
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
         "--new-session", "run closed role batch"],
        cwd=workspace, env=env, stdin=subprocess.DEVNULL, capture_output=True,
        encoding="utf-8", errors="replace", timeout=45,
    )


def verify():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cli", "storage", "reference", "core-source", "scratch", "output"):
        parser.add_argument(f"--{name}", required=True, type=pathlib.Path)
    parser.add_argument("--build", choices=BUILDS, default="after")
    parser.add_argument("--cli-receipt", type=pathlib.Path)
    args = parser.parse_args()
    tree, cli_digest = BUILDS[args.build]
    hashes = PINNED | {"cli": cli_digest}
    if args.cli_receipt:
        receipt = json.loads(args.cli_receipt.read_text(encoding="utf-8"))
        check(receipt["tree"] == tree, "CLI receipt uses a different tree")
        check(receipt.get("elf_sha256", receipt.get("cli_sha256")) == cli_digest,
              "CLI receipt differs from known hash")
    cli, storage, reference = (getattr(args, x).resolve(strict=True)
                               for x in ("cli", "storage", "reference"))
    helper = args.core_source / "examples/modules/component_runtime.py"
    pins = {"cli": cli, "storage": storage, "reference": reference, "helper": helper}
    check(args.output.resolve() not in {p.resolve() for p in pins.values()}
          | {HERE / "verify.py", HERE / "role_batch_worker.py"}, "output would overwrite an input")
    for name, path in pins.items():
        check(digest(path) == hashes[name], f"wrong {name} input for {tree}")

    with tempfile.TemporaryDirectory(prefix="proteus-role-choice-",
                                     dir=args.scratch.resolve(strict=True)) as scratch:
        top = pathlib.Path(scratch)
        worker = top / "role_batch_worker.py"
        shutil.copyfile(HERE / worker.name, worker)
        shutil.copyfile(helper, top / helper.name)
        roles = []
        for label in ("safe", "writer_dummy"):
            path = top / f"{label}.json"
            write_json(path, config(worker, cli, reference, storage,
                                    "leaf", {"label": label}, []))
            roles.append({"name": label, "description": "closed synthetic role",
                          "config": str(path), "timeout_ms": 20000, "max_processes": 3,
                          "parallel_safe": label == "safe"})
        fixed_inputs = {path: digest(path) for path in (
            *pins.values(), worker, top / helper.name, top / "safe.json", top / "writer_dummy.json",
        )}
        driver = top / "driver.json"
        verified = {}
        parent = config(worker, cli, reference, storage, "choice", {"strategy": None}, roles)
        fixed_parent = json.dumps(parent, sort_keys=True)
        for selected, expected in (("eligible", ("safe", "safe", "safe")),
                                   ("mixed", ("safe", "writer_dummy", "safe"))):
            workspace = top / selected
            workspace.mkdir(mode=0o700)
            parent["module_config"]["workflow"]["choice"]["strategy"] = selected
            write_json(driver, parent)
            parent["module_config"]["workflow"]["choice"]["strategy"] = None
            check(json.dumps(parent, sort_keys=True) == fixed_parent, "parent config drifted")
            result = launch(cli, driver, workspace)
            check(result.returncode == 0 and ROOT_SUMMARY in result.stdout,
                  f"{selected}: {result.returncode}: {result.stdout[-2000:]} {result.stderr[-2000:]}")
            read = lambda name: json.loads((workspace / (name + ".json")).read_text())
            start = {item: read(f"start-{item}") for item in "ABC"}
            finish = {item: read(f"finish-{item}") for item in "ABC"}
            release = read("released-A")
            check(tuple(start[item]["role"] for item in "ABC") == expected, "wrong leaf roles")
            check(all(start[item]["core_pid"] == finish[item]["core_pid"] for item in "ABC"),
                  "leaf completion came from another process")
            pids = {start[item]["core_pid"] for item in "ABC"}
            check(len(pids) == 3 and all(type(pid) is int and pid > 1 for pid in pids),
                  "not three independent real child Core processes")
            check(sorted(path.stem for path in workspace.glob("gate-*.json")) == ["gate-A", "gate-B", "gate-C"],
                  "not exactly one authorization per concrete call")
            for item, role in zip("ABC", expected):
                check(read(f"gate-{item}") == {"task": item, "role": role, "grants": []},
                      "permission input differed")
            check(all(start[item]["t_ns"] < finish[item]["t_ns"] for item in "ABC"), "invalid interval")
            if selected == "eligible":
                check(release["both_entered"]
                      and max(start[item]["t_ns"] for item in "ABC") < release["t_ns"]
                      and release["t_ns"] < min(finish[item]["t_ns"] for item in "ABC"),
                      "all three peers did not overlap at the A marker")
            else:
                check(not release["both_entered"]
                      and finish["A"]["t_ns"] < start["B"]["t_ns"]
                      and finish["B"]["t_ns"] < start["C"]["t_ns"],
                      "a mixed batch was not wholly serial")
            check(all(digest(path) == sha for path, sha in fixed_inputs.items()),
                  "worker, role files, or pinned artifacts changed")
            verified[selected] = {
                "summary": ROOT_SUMMARY,
                "roles": list(expected),
                "all_three_at_A_latch": release["both_entered"],
                "three_distinct_Cores": True, "ordered_correlated_results": True,
                "independent_policy_evaluations": 3,
                "entry_ns_relative": {item: start[item]["t_ns"] - start["A"]["t_ns"] for item in "ABC"},
                "finish_ns_relative": {item: finish[item]["t_ns"] - start["A"]["t_ns"] for item in "ABC"},
                "A_release_ns_relative": release["t_ns"] - start["A"]["t_ns"],
            }
        proof = {"core_tree": tree, "input_sha256": hashes, "actual_task_batch_width": 3,
                 "workflow_sha256": digest(worker), "cases": verified}
        args.output.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
        return proof


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
