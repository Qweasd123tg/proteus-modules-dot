#!/usr/bin/env python3
"""Verify the 05e production series in isolated Git indexes, then optionally apply it."""
import argparse, hashlib, os, re, subprocess, tempfile
from pathlib import Path

DOT = "fd6fdc0f72a286d868f76f49e38a1851de6c32a6"
PINS = {
    "core": ("339d1582ac9b197b5c83e000545daf628b0e1bef", "25ec7eb19b9c9ac5666125bd9040e9b18b450e51",
             "656e5d2c9fd5b7b257c8c1bfc3e455175241d364", 15),
    "modules": ("d6375caeeb948e7da9d495f2fe224e7d500ad25c", "f2bd7fd13b0bc3f93e129147c4fab2dc6f4d30b7",
                "d22805f5d4bae74b2592d74875f4b9ec927e8d73", 24),
}
SERIES_SHA256 = "3214d3a82b8cefe27e09ee55882d3314ddd61f34a2cc9b3a5f89ecdbd5fa4927"
ENV = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}

def git(repo, *args, index=None, data=None):
    env = ENV.copy()
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    return subprocess.run(
        ["git", "-C", str(repo), *args], env=env, input=data,
        stdout=subprocess.PIPE, check=True,
    ).stdout

def check(condition, detail):
    if not condition:
        raise SystemExit(detail)

def state(repo):
    return git(repo, "status", "--porcelain=v1", "--untracked-files=all")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dot", type=Path, required=True, help="existing Dot repository")
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--modules", type=Path, required=True)
    parser.add_argument("--series", type=Path, default=Path(__file__).with_name("series.tsv"))
    parser.add_argument("--apply", action="store_true", help="after both proofs succeed, update separate clean worktrees")
    args = parser.parse_args()
    repos = {k: getattr(args, k).resolve(strict=True) for k in PINS}
    dot = args.dot.resolve(strict=True)
    check(len({dot, *repos.values()}) == 3, "repositories must be distinct")
    series = args.series.read_bytes()
    check(hashlib.sha256(series).hexdigest() == SERIES_SHA256, "series.tsv does not match the verified file")
    patches = {name: [] for name in PINS}
    for line in series.decode().splitlines():
        name, checksum, out, path = line.split("\t")
        check(name in patches and re.fullmatch("[0-9a-f]{40}", out) and path.startswith("architecture/"), "invalid series entry")
        patch = git(dot, "show", DOT + ":" + path)
        check(hashlib.sha256(patch).hexdigest() == checksum, "patch bytes differ: " + path)
        patches[name].append((out, path, patch))
    if args.apply:
        for name, repo in repos.items():
            commit, _, _, _ = PINS[name]
            check(git(repo, "rev-parse", "HEAD").decode().strip() == commit and not state(repo),
                  "start from a clean separate checkout at " + name + " " + commit)

    # Complete both scratch-index proofs before changing a worktree.
    with tempfile.TemporaryDirectory(prefix="proteus-05e-index-") as tmp:
        for name, repo in repos.items():
            commit, base, final, count = PINS[name]
            index = Path(tmp) / name
            check(git(repo, "rev-parse", commit + "^{tree}").decode().strip() == base, "wrong base: " + name)
            check(len(patches[name]) == count, "wrong patch count: " + name)
            git(repo, "read-tree", commit, index=index)
            for tree, path, patch in patches[name]:
                git(repo, "apply", "--cached", "--whitespace=nowarn", "-", index=index, data=patch)
                check(git(repo, "write-tree", index=index).decode().strip() == tree, "wrong result: " + path)
            check(tree == final, "unexpected final tree: " + name)
            for _, _, patch in reversed(patches[name]):
                git(repo, "apply", "--cached", "--reverse", "--whitespace=nowarn", "-", index=index, data=patch)
            check(git(repo, "write-tree", index=index).decode().strip() == base, "reverse proof failed: " + name)
            print(f"{name}: {count} patches forward and reverse, {final}", flush=True)

    if args.apply:
        for name, repo in repos.items():
            commit, _, _, _ = PINS[name]
            check(git(repo, "rev-parse", "HEAD").decode().strip() == commit and not state(repo),
                  "worktree changed during proof: " + name)
        for name, repo in repos.items():
            for tree, path, patch in patches[name]:
                git(repo, "apply", "--index", "--whitespace=nowarn", "-", data=patch)
                check(git(repo, "write-tree").decode().strip() == tree, "wrong staged tree: " + path)

if __name__ == "__main__":
    main()
