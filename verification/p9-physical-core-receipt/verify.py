#!/usr/bin/env python3
"""Read-only consistency receipt for Core in a quiescent Linux partial Portable."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


def need(ok, message):
    if not ok:
        raise ValueError(message)


def git(checkout, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="", LC_ALL="C")
    return subprocess.check_output(
        ["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
         "-C", checkout, *args], env=env)


def file_at(root, dirname, name, executable=False):
    # Do not follow a symlink to an old, unbundled Core. Do not open a FIFO blocking.
    directory = os.open(dirname, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
    finally:
        os.close(directory)
    f = os.fdopen(fd, "rb")
    mode = os.fstat(fd).st_mode
    if not stat.S_ISREG(mode) or (executable and not mode & 0o111):
        f.close()
        raise ValueError(f"{dirname}/{name} is not a regular {'executable' if executable else 'file'}")
    return f


def verify(a):
    need(re.fullmatch("[0-9a-f]{40}", a.expected_commit) and
         re.fullmatch("[0-9a-f]{40}", a.expected_tree), "expected full Git commit and tree pins")
    checkout = a.core.resolve(strict=True)
    need(Path(os.fsdecode(git(checkout, "rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve()
         == checkout, "--core must point at the checkout root")
    commit = git(checkout, "rev-parse", "--verify", "HEAD^{commit}").strip().decode()
    tree = git(checkout, "rev-parse", "--verify", "HEAD^{tree}").strip().decode()
    need(commit == a.expected_commit, "checkout commit differs from expected commit")
    need(tree == a.expected_tree, "checkout tree differs from expected tree")
    need(all(entry.startswith(b"H ") for entry in git(checkout, "ls-files", "-v", "-z").split(b"\0") if entry),
         "checkout uses nonstandard index entries; use an ordinary clean checkout")
    need(not git(checkout, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                 "--ignore-submodules=none"), "dirty checkout (staged, unstaged or untracked files)")
    root = os.open(a.bundle, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with file_at(root, "share", "release-sources.json") as f:
            record = json.load(f)
        need(record.get("build_mode") == "partial" and
             isinstance(record.get("build_components"), list) and "core" in record["build_components"],
             "not a partial build explicitly selecting core")
        source = record["sources"]["Proteus-core"]
        need(source["commit"] == commit and source["dirty"] is False, "Core source receipt mismatch")
        digest = record["binary_sha256"]["proteus"]
        need(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest),
             "missing/invalid shipped Core digest")
        with file_at(root, "bin", "proteus", executable=True) as f:
            size = os.fstat(f.fileno()).st_size
            need(size > 0, "shipped Core is empty")
            actual = hashlib.file_digest(f, "sha256").hexdigest()
        need(actual == digest, "shipped bin/proteus differs from receipt")
        if a.expected_shipped_sha256 is not None:
            need(actual == a.expected_shipped_sha256, "shipped Core differs from independent digest")
    finally:
        os.close(root)
    return dict(check="partial-portable-core-files", commit=commit, tree=tree,
                shipped_path="bin/proteus", shipped_sha256=actual, size_bytes=size,
                independent_binary_pin=a.expected_shipped_sha256 is not None)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--expected-commit", required=True)
    p.add_argument("--expected-tree", required=True)
    p.add_argument("--expected-shipped-sha256")
    try:
        print(json.dumps(verify(p.parse_args()), sort_keys=True))
    except (OSError, ValueError, KeyError, AttributeError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"REJECT: {exc}")
