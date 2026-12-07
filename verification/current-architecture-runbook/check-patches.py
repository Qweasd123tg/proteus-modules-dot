#!/usr/bin/env python3
"""Check the seven-step headless patch bundle without touching source worktrees."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

def require(condition, message):
    if not condition:
        raise SystemExit(message)

ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS="0",
           GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")

def git(args, *, env=ENV):
    result = subprocess.run(["git", *map(str, args)], env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    require(result.returncode == 0, result.stderr.strip() or "git failed")
    return result.stdout.strip()

def tree_for(repo, commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit) is not None, "expected a full commit SHA")
    require(git(["-C", repo, "cat-file", "-t", commit]) == "commit",
            f"{commit} is not a commit")
    return git(["-C", repo, "rev-parse", "--verify", f"{commit}^{{tree}}"])

def patch_set(name, repo, manifest, parent, bundle, release_commit):
    source_commit = manifest["upstream_base_commit"]
    source_tree = tree_for(repo, source_commit)
    objects = git(["-C", repo, "rev-parse", "--path-format=absolute", "--git-path", "objects"])
    require(":" not in objects, "object-directory path contains ':'")
    isolated = parent / name
    git(["init", "--bare", "-q", isolated])
    env = ENV | {"GIT_ALTERNATE_OBJECT_DIRECTORIES": objects}
    cmd = lambda *a: git(["--git-dir", isolated, *a], env=env)
    cmd("read-tree", source_commit)
    steps = []
    for entry in manifest["patches"]:
        p = (bundle / entry["path"]).resolve(strict=True)
        require(p.is_relative_to(bundle) and p.is_file(), "patch path leaves bundle")
        data = p.read_bytes()
        require(hashlib.sha256(data).hexdigest() == entry["sha256"],
                f"modified patch: {entry['path']}")
        cmd("apply", "--cached", "--check", p)
        cmd("apply", "--cached", p)
        require(cmd("write-tree") == entry["result_tree"], f"unexpected tree: {entry['path']}")
        steps.append((entry["path"], entry["result_tree"], p))
    candidate = cmd("write-tree")
    require(candidate == manifest["candidate_tree"], "unexpected final candidate tree")
    for _, _, p in reversed(steps):
        cmd("apply", "--cached", "--reverse", p)
    require(cmd("write-tree") == source_tree, "reverse order did not restore initial tree")
    if release_commit:
        require(tree_for(repo, release_commit) == candidate,
                f"{name}: release commit does not contain the checked candidate tree")
    return {
        "upstream_base_commit": source_commit,
        "upstream_base_tree": source_tree,
        "candidate_tree": candidate,
        "committed_candidate_verified": release_commit,
        "patched_steps": [{"path": p, "tree": t} for p, t, _ in steps],
        "reverse_restored_upstream_tree": True,
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("core", "modules", "bundle"):
        p.add_argument("--"+n, type=Path, required=True)
    for n in ("core", "modules"):
        p.add_argument("--"+n+"-release-commit")
    a = p.parse_args()
    bundle = a.bundle.resolve(strict=True)
    manifest = json.loads(Path(__file__).resolve().with_name("patch-set.json").read_text())
    with tempfile.TemporaryDirectory(prefix="proteus-tree-check-") as td:
        result = {n: patch_set(n, getattr(a, n).resolve(strict=True), manifest[n],
                               Path(td), bundle, getattr(a, n+"_release_commit"))
                  for n in ("core", "modules")}
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
