#!/usr/bin/env python3
"""Prepare a disposable, exactly staged 05e Cargo test pair; never invoke Cargo."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import subprocess
import tempfile
import tomllib


DOT_SNAPSHOT = "fd6fdc0f72a286d868f76f49e38a1851de6c32a6"
CORE_TREE = "656e5d2c9fd5b7b257c8c1bfc3e455175241d364"
MODULES_TREE = "d22805f5d4bae74b2592d74875f4b9ec927e8d73"
UPSTREAM_GIT = "https://github.com/Proteus-harness/Proteus-core.git"
UPSTREAM_REV = "63f8571997f0b1525826fe1223a58b457f1d8218"
PINS = (
    "proteus-session-semantics", "proteus-module-sdk", "proteus-contracts",
    "proteus-module-protocol", "proteus-process-host", "proteus-core",
)
LOCAL_PACKAGES = (*PINS, "proteus-kernel-contracts", "proteus-kernel")
WORKER = "proteus-session-storage-module"


class Refusal(Exception):
    """The requested operation did not satisfy the clean-pair gate."""


def need(condition: bool, reason: str) -> None:
    if not condition:
        raise Refusal(reason)


def git(repo: Path, *args: str) -> bytes:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS="0")
    result = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-C", str(repo), *args],
        env=env, capture_output=True, check=False,
    )
    need(result.returncode == 0, f"{repo.name}: git {args[0]} failed: {os.fsdecode(result.stderr).strip()}")
    return result.stdout


def git_path(raw: bytes) -> str:
    path = os.fsdecode(raw)
    pp = PurePosixPath(path)
    need(not pp.is_absolute() and path == pp.as_posix() and
         all(part not in (".", "..", ".git") for part in path.split("/")) and
         all(ord(c) >= 32 and ord(c) != 127 for c in path), f"unsafe Git path: {path!r}")
    return path


def git_objects(repo: Path, tree: str) -> dict[str, tuple[str, str]]:
    need(re.fullmatch("[0-9a-f]{40}", tree) is not None, "expected full pin")
    need(git(repo, "cat-file", "-t", tree).strip() == b"tree", f"{repo.name}: pin is not a tree")
    expected: dict[str, tuple[str, str]] = {}
    for record in git(repo, "ls-tree", "-rz", tree).split(b"\0"):
        if not record:
            continue
        header, path = record.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = git_path(path)
        need(kind == "blob" and mode in ("100644", "100755") and name not in expected,
             f"{repo.name}: unsupported tree entry: {name}")
        expected[name] = (mode, oid)
    actual = {}
    for record in git(repo, "ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        header, path = record.split(b"\t", 1)
        mode, oid, stage = header.decode("ascii").split()
        name = git_path(path)
        need(stage == "0" and name not in actual, f"{repo.name}: unmerged index: {name}")
        actual[name] = (mode, oid)
    mismatched = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
    need(not mismatched, f"{repo.name}: index differs from {tree}: {mismatched[:6]}")
    return expected


def blob_sha(path: Path, length: int) -> str:
    h = hashlib.sha1(f"blob {length}\0".encode("ascii"), usedforsecurity=False)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def secure_dir(path: Path) -> Path:
    path = path.absolute()
    need(path.resolve(strict=True) == path and path.is_dir(), f"not a real directory: {path}")
    return path


def verify_checkout(repo: Path, tree: str, *, redirected: bytes | None = None) -> None:
    secure_dir(repo)
    own_git = secure_dir(repo / ".git")
    need(git(repo, "rev-parse", "--show-toplevel").rstrip(b"\n") == os.fsencode(repo) and
         git(repo, "rev-parse", "--absolute-git-dir").rstrip(b"\n") == os.fsencode(own_git) and
         git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").rstrip(b"\n") == os.fsencode(own_git),
         f"{repo.name}: require an independent checkout, not a linked worktree")
    expected = git_objects(repo, tree)
    allowed_dirs = {
        str(parent) for name in expected for parent in PurePosixPath(name).parents
        if str(parent) != "."
    }
    seen = set()
    stack = [repo]
    while stack:
        current = stack.pop()
        for entry in sorted(current.iterdir()):
            if current == repo and entry.name == ".git":
                continue
            rel = entry.relative_to(repo).as_posix()
            st = entry.lstat()
            if stat.S_ISDIR(st.st_mode):
                need(rel in allowed_dirs, f"{repo.name}: extra directory: {rel}")
                stack.append(entry)
                continue
            need(stat.S_ISREG(st.st_mode) and rel in expected and st.st_nlink == 1,
                 f"{repo.name}: untracked, linked, or improper file: {rel}")
            mode, oid = expected[rel]
            need(bool(st.st_mode & stat.S_IXUSR) == (mode == "100755"),
                 f"{repo.name}: file mode differs: {rel}")
            seen.add(rel)
            if redirected is not None and rel == "Cargo.toml":
                need(entry.read_bytes() == redirected, f"{repo.name}: redirect differs from exact prepared bytes")
            elif not (redirected is not None and rel == "Cargo.lock"):
                need(blob_sha(entry, st.st_size) == oid, f"{repo.name}: unstaged bytes differ: {rel}")
    need(seen == expected.keys(), f"{repo.name}: missing files: {sorted(expected.keys() - seen)[:6]}")


def redirected_manifest(original: bytes, core: Path) -> bytes:
    text = original.decode("utf-8")
    before = tomllib.loads(text)["workspace"]["dependencies"]
    replacements = {}
    for name in PINS:
        item = before[name]
        need(isinstance(item, dict) and item.get("git") == UPSTREAM_GIT and item.get("rev") == UPSTREAM_REV,
             f"unexpected dependency source: {name}")
        if name == "proteus-module-sdk":
            need(item.get("default-features") is False, "SDK default features no longer disabled")
        path = core / "crates" / name
        need(tomllib.loads((path / "Cargo.toml").read_text(encoding="utf-8"))["package"]["name"] == name,
             f"local crate has wrong package name: {name}")
        old = f'{name} = {{ git = "{UPSTREAM_GIT}", rev = "{UPSTREAM_REV}"'
        new = f"{name} = {{ path = " + json.dumps(str(path), ensure_ascii=False)
        needle = r"(?m)^" + re.escape(old) + r"(?=[, }])"
        text, count = re.subn(needle, lambda _: new, text)
        need(count == 1, f"expected exactly one literal redirect for {name}, got {count}")
        replacements[name] = {k: v for k, v in item.items() if k not in ("git", "rev")} | {"path": str(path)}
    parsed = tomllib.loads(text)
    pristine = tomllib.loads(original.decode("utf-8"))
    pristine["workspace"]["dependencies"].update(replacements)
    need(parsed == pristine, "redirect changes unrelated manifest semantics")
    return text.encode("utf-8")


def source_pair(root: Path, core_name: str, modules_name: str) -> tuple[Path, Path]:
    need(all(re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]*", v) for v in (core_name, modules_name))
         and len({core_name, modules_name, "target-core", "target-modules"}) == 4,
         "require two distinct source directories directly inside the scratch root")
    return secure_dir(root / core_name), secure_dir(root / modules_name)


def check_metadata(doc: dict, root: Path, core: Path, modules: Path) -> None:
    need(doc.get("version") == 1 and doc.get("workspace_root") == str(modules),
         "metadata is not for this Modules workspace")
    need(doc.get("target_directory") == str(root / "target-modules"), "metadata used unexpected target directory")
    if "build_directory" in doc:
        need(doc["build_directory"] == str(root / "target-modules"), "metadata used unexpected build directory")
    packages = doc["packages"]
    nodes = {node["id"]: node for node in doc["resolve"]["nodes"]}
    for name in LOCAL_PACKAGES:
        matches = [p for p in packages if p.get("name") == name]
        expected = str(core / "crates" / name / "Cargo.toml")
        need(len(matches) == 1 and matches[0].get("manifest_path") == expected and
             "source" in matches[0] and matches[0]["source"] is None and matches[0]["id"] in nodes,
             f"{name}: expected exactly one resolved local instance at {expected}")
    matches = [p for p in packages if p.get("name") == WORKER]
    need(len(matches) == 1 and matches[0].get("manifest_path") ==
         str(modules / "components" / "session-storage-module" / "Cargo.toml") and
         matches[0]["id"] in doc["workspace_members"] and
         "private-record-store" in nodes[matches[0]["id"]]["features"],
         "metadata did not resolve this Modules worker with private-record-store")


def replace_manifest(path: Path, original: bytes, replacement: bytes) -> None:
    # All checks precede the one atomic edit; no Cargo.lock, index, target or Core changes.
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and path.read_bytes() == original,
         "Cargo.toml changed after verification")
    fd, temp = tempfile.mkstemp(prefix=".cargo-05e-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            os.fchmod(handle.fileno(), stat.S_IMODE(st.st_mode))
            handle.write(replacement)
        now = path.lstat()
        need((now.st_dev, now.st_ino, now.st_size, now.st_mtime_ns) ==
             (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns), "Cargo.toml changed during preparation")
        os.replace(temp, path)
    finally:
        if os.path.lexists(temp):
            os.unlink(temp)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", required=True, type=Path, help="disposable root containing two independent checkouts")
    parser.add_argument("--core", default="core", help="Core child directory name")
    parser.add_argument("--modules", default="modules", help="Modules child directory name")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply", action="store_true", help="allow the atomic Modules manifest redirect; default is read-only")
    action.add_argument("--verify-metadata", type=Path, metavar="JSON", help="verify Cargo metadata JSON, do not run Cargo")
    args = parser.parse_args()
    try:
        root = secure_dir(args.scratch)
        need(root.parent != root and all(32 <= ord(c) != 127 for c in str(root)), "unsafe scratch path")
        core, modules = source_pair(root, args.core, args.modules)
        tc, tm = root / "target-core", root / "target-modules"
        verify_checkout(core, CORE_TREE)
        if args.verify_metadata is None:
            need(not os.path.lexists(tc) and not os.path.lexists(tm), "both target paths must be unused before preparation")
            verify_checkout(modules, MODULES_TREE)
        original = git(modules, "show", f"{MODULES_TREE}:Cargo.toml")
        redirect = redirected_manifest(original, core)
        if args.verify_metadata is not None:
            for target in (tc, tm):
                if os.path.lexists(target):
                    secure_dir(target)
            verify_checkout(modules, MODULES_TREE, redirected=redirect)
            check_metadata(json.loads(args.verify_metadata.read_bytes()), root, core, modules)
            state = "metadata-verified"
        elif args.apply:
            replace_manifest(modules / "Cargo.toml", original, redirect)
            state = "prepared"
        else:
            state = "preflight-only"
        print(json.dumps({
            "state": state, "dot_snapshot": DOT_SNAPSHOT, "core_tree": CORE_TREE,
            "modules_tree": MODULES_TREE, "core": str(core), "modules": str(modules),
            "target_core": str(tc), "target_modules": str(tm), "manifest_before_sha256": sha(original),
            "manifest_redirect_sha256": sha(redirect), "modules_lock_sha256": sha((modules / "Cargo.lock").read_bytes()),
            "offline_metadata_command": "cd " + shlex.quote(str(modules)) + " && " +
                shlex.join(["env", "CARGO_NET_OFFLINE=true", f"CARGO_TARGET_DIR={tm}", f"CARGO_BUILD_BUILD_DIR={tm}",
                            "cargo", "+1.95.0", "metadata", "--offline", "--format-version", "1",
                            "--features", f"{WORKER}/private-record-store"]),
        }, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, Refusal) as exc:
        parser.exit(1, f"05e Cargo preparation refused: {exc}\n")


if __name__ == "__main__":
    main()
