#!/usr/bin/env python3
"""Natural completion of clean and changed Git worktrees through real Core."""
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
BUILDS = {
    "after": ("1c938bd2da38d3995ad31fe9306df8b72bbe460b",
              "dfb18848808f2bd19347c79bc935483134cd9b7b79458b0490ba9f5dac158c37"),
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


def launch(cli, config_path, workspace, home):
    env = {key: str(home) for key in (
        "HOME", "TMPDIR", "PROTEUS_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
        "XDG_STATE_HOME", "XDG_DATA_HOME",
    )}
    env.update(PATH="/usr/bin:/bin", LANG="C", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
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

    top = args.scratch.absolute()
    assert top.parent.is_dir() and not top.exists() and not top.is_symlink()
    for target in (top.parent, pathlib.Path("/tmp")):
        assert shutil.disk_usage(target).free > 2**31
    top.mkdir(mode=0o700)
    repo, home = top / "repo", top / "home"
    repo.mkdir(mode=0o700)
    home.mkdir(mode=0o700)
    worker = top / "role_batch_worker.py"
    shutil.copyfile(HERE / worker.name, worker)
    shutil.copyfile(helper, top / helper.name)

    git_env = {"HOME":str(home), "PATH":"/usr/bin:/bin", "LC_ALL":"C",
               "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null"}
    def git(path, *cmd):
        return subprocess.check_output(
            ["git","-C",str(path),*cmd], env=git_env, text=True, timeout=10,
        ).strip()
    git(repo, "init", "-q", "-b", "main")
    (repo/"baseline.txt").write_text("fixture baseline\n")
    git(repo, "add", "baseline.txt")
    git(repo, "-c","user.name=Fixture","-c","user.email=fixture@example.invalid",
        "commit", "-qm", "baseline")
    main_before = {k: git(repo,*cmd) for k,cmd in {
        "head":("rev-parse","HEAD"),"index":("ls-files","--stage"),
        "branch":("branch","--show-current"),"status":("status","--porcelain"),
    }.items()}

    child_profile = top / "safe.json"
    write_json(child_profile, config(worker, cli, reference, storage, "leaf", {"label":"safe"}, []))
    roles = [{"name":"safe","description":"synthetic task in Git worktree",
              "config":str(child_profile),"timeout_ms":20000,"max_processes":1,
              "parallel_safe":False,"isolation":"worktree"}]
    driver = top / "driver.json"
    write_json(driver, config(worker, cli, reference, storage, "choice", {"strategy":"eligible"}, roles))
    proof = launch(cli, driver, repo, home)
    check(proof.returncode == 0, proof.stdout[-1600:] + proof.stderr[-1600:])
    records = [line.split("WORKTREE_RESULT=", 1)[1] for line in proof.stdout.splitlines()
               if "WORKTREE_RESULT=" in line]
    raw, = records
    data = json.loads(raw)
    clean, dirty = (pathlib.Path(data[item]["cwd"]) for item in ("A","B"))
    expected_parent = repo / ".proteus" / "worktrees"
    assert clean.parent == dirty.parent == expected_parent and clean != dirty
    assert not clean.exists() and dirty.is_dir()
    assert (dirty/"authored-result.txt").read_text() == "only in B checkout\n"
    assert data["A"]["removed_note"] and not data["A"]["retained_note"] and not data["A"]["task_locator"]
    assert not data["B"]["removed_note"] and data["B"]["retained_note"] and not data["B"]["task_locator"]
    assert all(not data[item]["backend_resumable"] for item in ("A", "B"))
    assert not (repo/"authored-result.txt").exists()
    assert (repo/"baseline.txt").read_text() == "fixture baseline\n"
    main_after = {k: git(repo,*cmd) for k,cmd in {
        "head":("rev-parse","HEAD"),"index":("ls-files","--stage"),
        "branch":("branch","--show-current"),"status":("status","--porcelain"),
    }.items()}
    assert main_after == main_before and main_before["status"] == ""
    listed = git(repo, "worktree","list","--porcelain").splitlines()
    assert [line[9:] for line in listed if line.startswith("worktree ")] == [str(repo),str(dirty)]
    branches = git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/").splitlines()
    assert branches == ["main", "proteus/" + dirty.name]
    assert git(dirty, "rev-parse","HEAD") == main_before["head"]
    assert git(dirty, "status","--porcelain") == "?? authored-result.txt"
    assert [json.loads((top/f"gate-{i}.json").read_text()) for i in ("A","B")] == [
        {"task":"A","role":"safe","grants":[]},{"task":"B","role":"safe","grants":[]}]
    report = {"tree":tree,"binary_sha256":hashes,"original_repository_unchanged":True,
        "done_without_changes_checkout_and_branch_removed":True,
        "done_with_change_preserved_both_file_and_checkout":True,
        "backend_resumable_for_either_result":False,"retained_path_and_branch_reported_without_task_locator":True,
        "fixture_only_direct_marker_not_product_write_tool":True}
    args.output.write_text(json.dumps(report,indent=2)+"\n")
    return report


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
