#!/usr/bin/env python3
"""Build two matched, opt-in, Linux CLI executables, without installing them."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import tomllib
from urllib.parse import unquote, urlsplit

TARGETS = {
    "core": ("proteus-core", "proteus", "crates/proteus-core",
             ["private-conversation"]),
    "modules": ("proteus-session-storage-module", "proteus-session-storage-module",
                "components/session-storage-module",
                ["private-conversation", "private-owner-resolution", "private-record-store"]),
}
CORE_DEPS = {
    "proteus-session-semantics", "proteus-module-sdk", "proteus-contracts",
    "proteus-module-protocol", "proteus-process-host", "proteus-core",
}
MIB = 1024 ** 2
FLOOR = 2048 * MIB


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git(source, *args):
    return subprocess.check_output(["git", "-C", source, *args], text=True).strip()


def validate_sources(roots, pins, overlay_lock):
    snapshot = {}
    for role, source in roots.items():
        require(Path(git(source, "rev-parse", "--show-toplevel")).resolve() == source,
                f"{role}: expected repository root")
        tree = git(source, "write-tree")
        require(tree == pins[role], f"{role}: staged tree {tree}, expected {pins[role]}")
        changed = set(git(source, "diff", "--name-only").splitlines())
        untracked = git(source, "ls-files", "-o", "--exclude-standard")
        require(not untracked, f"{role}: untracked source files")
        allowed = {"Cargo.toml", "Cargo.lock"} if role == "modules" else set()
        require(changed <= allowed, f"{role}: unstaged source changes: {sorted(changed - allowed)}")
        snapshot[role] = {"source": str(source), "tree": tree,
                          "manifest_sha256": digest(source / "Cargo.toml"),
                          "lock_sha256": digest(source / "Cargo.lock")}
    require(snapshot["modules"]["lock_sha256"] == overlay_lock,
            "Modules Cargo.lock does not match explicit build-input pin")
    src = roots["modules"]
    staged = tomllib.loads(git(src, "show", ":Cargo.toml"))
    actual = tomllib.loads((src / "Cargo.toml").read_text())
    desired = staged["workspace"]["dependencies"]
    effective = actual["workspace"]["dependencies"]
    for name in sorted(CORE_DEPS):
        matching = (roots["core"] / "crates" / name).resolve(strict=True)
        expected = dict(desired[name])
        for key in ("git", "rev", "branch", "tag", "path"):
            expected.pop(key, None)
        current = dict(effective[name])
        require("path" in current, f"{name}: expected an explicit path to the paired Core")
        current_path = (src / current.pop("path")).resolve(strict=True)
        require(current_path == matching and current == expected,
                f"{name}: unexpected path or dependency flags")
        desired[name] = effective[name]
    require(actual == staged, "Modules Cargo.toml changes more than paired Core dependency paths")
    return snapshot


def select_artifact(role, roots, log):
    """Select the exact non-test binary metadata delivered in Cargo's build stream."""
    package, target, relative, features = TARGETS[role]
    expected_manifest = roots[role] / relative / "Cargo.toml"
    manifest = tomllib.loads(expected_manifest.read_text())
    expected_version = manifest["package"]["version"]
    entries = [entry for entry in manifest["bin"] if entry["name"] == target]
    entry, = entries
    expected_main = expected_manifest.parent / entry["path"]
    protocol_manifest = roots["core"] / "crates/proteus-module-protocol/Cargo.toml"
    candidates = []
    protocol_features = set()
    with log.open() as stream:
        for line in stream:
            record = json.loads(line)
            if record.get("reason") != "compiler-artifact":
                continue
            name = record["target"]["name"]
            if name == "proteus_module_protocol" and record["target"]["kind"] == ["lib"]:
                require(Path(record["manifest_path"]).resolve() == protocol_manifest,
                        f"{role}: protocol was compiled from a different Core checkout")
                protocol_features.add(tuple(sorted(record["features"])))
            if name != target or not record.get("executable"):
                continue
            require(Path(record["manifest_path"]).resolve() == expected_manifest,
                    f"{role}: unexpected manifest for selected binary")
            require(manifest["package"]["name"] == package
                    and Path(record["target"]["src_path"]).resolve() == expected_main,
                    f"{role}: unexpected source of selected binary")
            pkgid = urlsplit(record["package_id"])
            require(pkgid.scheme == "path+file" and not pkgid.netloc
                    and Path(unquote(pkgid.path)).resolve() == expected_manifest.parent
                    and pkgid.fragment in {expected_version, f"{package}@{expected_version}"},
                    f"{role}: unexpected package for selected binary")
            require(record["target"]["kind"] == ["bin"] and record["profile"]["test"] is False,
                    f"{role}: refusing non-executable binary target or libtest artifact")
            require(sorted(record["features"]) == features,
                    f"{role}: unexpected artifact feature set {record['features']}")
            candidates.append(record)
    require(len(candidates) == 1, f"{role}: expected exactly one matching binary artifact")
    selected = candidates[0]
    required_protocol = {"private-conversation", "private-owner-resolution"}
    require(protocol_features and all(required_protocol.issubset(features) and
                "private-conversation-fixture" not in features for features in protocol_features),
            f"{role}: unexpected private protocol feature set {sorted(protocol_features)}")
    return selected, sorted(protocol_features)


def validate_binary(role, identity, target_dir):
    identity = identity.resolve(strict=True)
    require(identity.is_relative_to(target_dir) and identity.is_file(),
            f"{role}: artifact path is outside its Cargo target")
    require(os.access(identity, os.X_OK), f"{role}: binary is not executable")
    with identity.open("rb") as stream:
        require(stream.read(4) == b"\x7fELF", f"{role}: this stand accepts Linux ELF only")
    return identity


def run_build(command, source, env, paths, log, err):
    started = time.monotonic()
    with log.open("x") as stdout, err.open("x") as stderr:
        with subprocess.Popen(command, cwd=source, env=env, stdout=stdout, stderr=stderr,
                              start_new_session=True) as child:
            lowest = [shutil.disk_usage(p).free for p in paths]
            try:
                while child.poll() is None:
                    lowest = [min(old, shutil.disk_usage(p).free) for old, p in zip(lowest, paths)]
                    require(min(lowest) >= FLOOR + 64 * MIB, "disk floor; stopped the build")
                    time.sleep(.5)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                        child.wait()
            require(child.returncode == 0, f"Cargo exited {child.returncode}; see {err}")
    return {"seconds": round(time.monotonic() - started, 3), "min_free_bytes": lowest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for role in TARGETS:
        parser.add_argument(f"--{role}", type=Path, required=True)
        parser.add_argument(f"--{role}-tree", required=True)
        parser.add_argument(f"--{role}-cargo-home", type=Path, required=True)
        parser.add_argument(f"--{role}-target", type=Path,
                            help="optional trusted writable warm target; otherwise a fresh target")
    parser.add_argument("--modules-lock-sha256", required=True)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="must not exist")
    parser.add_argument("--lock", type=Path, help="if sharing a target, supply the common build lock")
    parser.add_argument("--core-debug0", action="store_true", help="match an existing Core dev cache")
    parser.add_argument("--plan", action="store_true", help="validate and print; never invoke Cargo")
    args = parser.parse_args()
    roots = {r: getattr(args, r).resolve(strict=True) for r in TARGETS}
    pins = {r: getattr(args, r + "_tree") for r in TARGETS}
    homes = {r: getattr(args, r + "_cargo_home").resolve(strict=True) for r in TARGETS}
    output_named = args.output.absolute()
    require(not output_named.exists() and not output_named.is_symlink(), "output already exists")
    output = output_named.parent.resolve(strict=True) / output_named.name
    require(not any(output.is_relative_to(root) or root.is_relative_to(output) for root in roots.values()),
            "keep output separate from source")
    targets = {}
    for role in TARGETS:
        warm = getattr(args, role + "_target")
        if warm:
            require(args.lock is not None, "sharing a Cargo target requires the common lock")
            target = warm.resolve(strict=True)
            require(not target.is_relative_to(output) and not output.is_relative_to(target),
                    "keep warm targets separate from the new output")
        else:
            target = output / f"target-{role}"
        require(not any(target.is_relative_to(root) or root.is_relative_to(target) for root in roots.values()),
                "keep targets separate from source")
        targets[role] = target
    a, b = targets.values()
    require(not a.is_relative_to(b) and not b.is_relative_to(a), "pair needs two distinct targets")
    toolchain = args.toolchain.resolve(strict=True)
    cargo = (toolchain / "bin/cargo").resolve(strict=True)
    rustc = (toolchain / "bin/rustc").resolve(strict=True)
    rustc_version = subprocess.check_output([rustc, "-Vv"], text=True).strip()
    host = next(line.split(": ", 1)[1] for line in rustc_version.splitlines() if line.startswith("host: "))
    require(sys.platform == "linux", "this isolated recipe currently supports Linux")
    commands = {}
    for role, (package, bin_name, _, _) in TARGETS.items():
        features = "private-conversation" if role == "core" else "private-conversation,private-owner-resolution"
        commands[role] = [str(cargo), "build", "-p", package, "--bin", bin_name,
                          "--no-default-features", "--features", features, "--locked", "--offline",
                          "--jobs", "2", "--message-format", "json-render-diagnostics"]
        if role == "core" and args.core_debug0:
            commands[role] += ["--config", "profile.dev.debug=0"]
    def source_state():
        return validate_sources(roots, pins, args.modules_lock_sha256)

    plan = {"commands": commands, "sources": source_state(), "output": str(output),
            "targets": {r: str(v) for r, v in targets.items()}, "rustc": rustc_version,
            "cargo_sha256": digest(cargo), "rustc_sha256": digest(rustc)}
    if args.plan:
        print(json.dumps(plan, indent=2))
        return

    lock_path = args.lock.resolve(strict=True) if args.lock else None
    require(not lock_path or lock_path.is_file(), "build lock is not a file")
    output.mkdir(mode=0o700)
    (output / "bin").mkdir()
    # No receipt after a partial build. Keep logs for diagnosing a failure.
    with (lock_path or output / "build.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(source_state() == plan["sources"], "build input changed since preflight")
        delivered = {}
        for role in ("modules", "core"):
            target = targets[role]
            target.mkdir(exist_ok=True)
            paths = [output, target, Path("/tmp")]
            require(min(shutil.disk_usage(p).free for p in paths) >= FLOOR + 180 * MIB,
                    "too little disk above floor; use suitable warm targets or free space")
            build_env = {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
            private_home = output / "home"
            private_home.mkdir(exist_ok=True)
            build_env.update(PATH=f"{toolchain}/bin:{toolchain}/lib/rustlib/{host}/bin/gcc-ld:"
                                  + "/usr/bin:/bin", HOME=str(private_home),
                             TMPDIR="/tmp", CARGO_HOME=str(homes[role]), CARGO_TARGET_DIR=str(target),
                             CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true", RUSTC=str(rustc))
            log, err = output / f"{role}.jsonl", output / f"{role}.log"
            timing = run_build(commands[role], roots[role], build_env, paths, log, err)
            event, protocol_features = select_artifact(role, roots, log)
            binary = validate_binary(role, Path(event["executable"]), target)
            if getattr(args, role + "_target") is not None:
                require(event["fresh"] is False,
                        f"{role}: warm target gave an already-built top-level binary; use a separate "
                        "new target for exact-tree provenance")
            dest = output / "bin" / TARGETS[role][1]
            size = binary.stat().st_size
            require(shutil.disk_usage(output).free >= FLOOR + size + 64 * MIB, "disk floor for copy")
            before = digest(binary)
            shutil.copy2(binary, dest)
            require(digest(dest) == before, f"{role}: binary copy digest mismatch")
            delivered[role] = {"path": str(dest.relative_to(output)), "bytes": size, "sha256": before,
                               "package_id": event["package_id"], "profile": event["profile"],
                               "features": event["features"], "protocol_features": protocol_features,
                               "cargo_fresh": event["fresh"], **timing}
        require(source_state() == plan["sources"], "build inputs changed during compilation")
        stamp = output / "build-provenance.json.partial"
        stamp.write_text(json.dumps({"variant": "p4-private-uninstalled", "bins": delivered, **plan},
                                    indent=2) + "\n")
        stamp.rename(output / "build-provenance.json")
    print(output / "build-provenance.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        sys.exit(str(error))
