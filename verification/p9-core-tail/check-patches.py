#!/usr/bin/env python3
"""Replay only the exact four-patch Core tail, offline in private Git indexes."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(
    GIT_CONFIG_NOSYSTEM="1",
    GIT_CONFIG_GLOBAL=os.devnull,
    GIT_NO_LAZY_FETCH="1",
    GIT_NO_REPLACE_OBJECTS="1",
    GIT_OPTIONAL_LOCKS="0",
    GIT_TERMINAL_PROMPT="0",
)


def git(*args, env=ENV, data=None):
    p = subprocess.run(["git", *map(str, args)], env=env, input=data or b"",
                       capture_output=True)
    if p.returncode:
        raise SystemExit(p.stderr.decode(errors="replace").strip() or "git failed")
    return p.stdout.decode().strip()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True,
                        help="local Git repository containing the staged base tree")
    parser.add_argument("--bundle", type=Path, required=True,
                        help="local Dot snapshot containing the four sibling files")
    args = parser.parse_args()
    spec = json.loads(Path(__file__).with_name("patch-set.json").read_text())
    base = spec["core_base_tree"]
    require(git("-C", args.core, "cat-file", "-t", base) == "tree",
            "materialize the eight-step base tree first")
    objects = git("-C", args.core, "rev-parse", "--path-format=absolute", "--git-path", "objects")
    require(":" not in objects, "object directory path includes ':'")

    patches = {}
    for name, entry in spec["patches"].items():
        data = (args.bundle / entry["path"]).read_bytes()
        require(hashlib.sha256(data).hexdigest() == entry["sha256"],
                f"unexpected patch bytes: {entry['path']}")
        require(git("hash-object", "--stdin", data=data) == entry["git_blob"],
                f"unexpected patch blob: {entry['path']}")
        patches[name] = data

    orders = {}
    with tempfile.TemporaryDirectory(prefix="proteus-core-tail-") as scratch:
        repo = Path(scratch) / "replay.git"
        git("init", "--bare", "--template=", "-q", repo)
        for name, steps in spec["orders"].items():
            env = ENV | {
                "GIT_DIR": str(repo),
                "GIT_ALTERNATE_OBJECT_DIRECTORIES": objects,
                "GIT_INDEX_FILE": str(Path(scratch) / f"{name}.index"),
            }

            def run(*cmd, data=None):
                return git(*cmd, env=env, data=data)

            run("read-tree", base)
            checked = []
            for key, expected in steps:
                data = patches[key]
                run("apply", "--cached", "--check", "-", data=data)
                run("apply", "--cached", "-", data=data)
                run("diff", "--cached", "--check", base)
                tree = run("write-tree")
                require(tree == expected, f"{name}/{key}: unexpected tree {tree}")
                checked.append({"patch": key, "tree": tree})
            require(run("write-tree") == spec["core_candidate_tree"],
                    f"{name}: unexpected final tree")
            for key, _ in reversed(steps):
                run("apply", "--cached", "--reverse", "--check", "-", data=patches[key])
                run("apply", "--cached", "--reverse", "-", data=patches[key])
            require(run("write-tree") == base, f"{name}: reverse did not restore the base")
            orders[name] = {"steps": checked, "reverse_restored": base}

    print(json.dumps({
        "scope": "offline cached-index replay only; no build, test execution, or package",
        "git": git("--version"),
        "base_tree": base,
        "candidate_tree": spec["core_candidate_tree"],
        "verified_patch_count": len(patches),
        "orders": orders,
    }, indent=2))


if __name__ == "__main__":
    main()
