#!/usr/bin/env python3
"""Exercise the pinned Portable plan, optionally check a committed Core candidate."""

import argparse
import contextlib
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

DESKTOP_COMMIT = "85bfbe765abe8c43f08b4ad76935e7a767fe5012"
CORE_TREE = "e2238326a4cbc999e36ff13827a438022bdc7c8b"
BLOBS = {
    "repositories.json": "67b4e9a0e4d6a5581ce6ce322545fa26a8637f11",
    "scripts/_fixture_source.py": "ec46f1e7ab960d258e86905aca5b8e0e64874e89",
    "scripts/component_names.py": "467afe1c0515d553b0dd5530b50dccfa916a712e",
    "scripts/portable.py": "611f0a4edd71dff838800871357ea200df30f0ca",
    "scripts/portable_state.py": "8a3235113447580dc835a989e5388b426fb7d868",
    "scripts/release_metadata.py": "8093fcf9589ee602203617f14b89407a33a273d6",
    "scripts/release_symbols.py": "fb806b6ded888277d34b91cf271103ebfa46d12c",
    "scripts/runtime_paths.py": "7ceaf57fb047a7c92fea0ebe3fa5f345227b9b0d",
    "scripts/sources.py": "cdb6ff4c9dd0b13f235c928e2901e120c384d36c",
    "scripts/test_release_portable_compatibility.py": "a55480cf04fc654b146d15d44acdc4f6bc7def15",
}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_scripts(root):
    for relative, expected in BLOBS.items():
        data = (root / relative).read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        require(blob == expected, f"unexpected source bytes: {relative}")


def check_plans(root):
    fixture = importlib.import_module("test_release_portable_compatibility")
    portable, state, _ = fixture.load_portable()
    cases = {
        "default": ([], ("desktop",)),
        "core_only": (["--components", "core"], ("core",)),
        "reuse_binaries": (["--reuse-binaries"], ()),
    }
    base = root / "build" / "proteus-dry-run-input-not-destination"
    target = root / "build" / "Proteus"
    require(portable.PORTABLE == target, "unexpected default installation target")
    plans = {}
    update = portable._update

    def observe(args, selected, destination):
        require(destination == target, "--base unexpectedly used as installation target")
        return update(args, selected, destination)

    with patch.multiple(portable, _update=observe, update_lock=fixture.forbidden,
                        read_record=fixture.forbidden, assemble=fixture.forbidden,
                        publish=fixture.forbidden, archive=fixture.forbidden):
        for label, (flags, selected) in cases.items():
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                portable.main([*flags, "--base", str(base), "--plan"])
            lines = [f"{name}: {'build' if name in selected else 'reuse ready base'}"
                     for name in state.COMPONENTS]
            require(output.getvalue().splitlines() == [f"Base: {base.resolve()}", *lines],
                    f"wrong plan: {label}")
            plans[label] = list(selected)
    return {"builds": plans, "base_is_input_only": True}


def check_core(root):
    sources = importlib.import_module("sources")
    metadata = importlib.import_module("release_metadata")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(PROTEUS_HARNESS_SOURCE=str(root), GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0",
               GIT_TERMINAL_PROMPT="0")
    with patch.dict(os.environ, env, clear=True):
        checkout = sources.resolve("harness")
        require(checkout == root, "unexpected Core source path")
        require(Path(subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"], cwd=root, text=True).strip()).resolve()
                == root, "the Core path is not the root of its own checkout")
        record = metadata.source_record("Proteus-core", checkout)
        tree = subprocess.check_output(
            ["git", "rev-parse", "--verify", "HEAD^{tree}"], cwd=root, text=True,
        ).strip()
    require(not record["dirty"], "Core checkout has staged, unstaged or untracked changes")
    require(tree == CORE_TREE, f"wrong committed Core tree; expected {CORE_TREE}")
    return {"commit": record["commit"], "tree": tree, "dirty": record["dirty"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desktop", type=Path, required=True, help="pinned Desktop source root")
    parser.add_argument("--core", type=Path, help="optional clean checkout of the 12-step Core")
    args = parser.parse_args()
    root = args.desktop.resolve(strict=True)
    check_scripts(root)
    sys.path.insert(0, str(root / "scripts"))
    result = {
        "scope": "local packaging plan; no Cargo, portable build, archive, or application",
        "desktop_scripts_from": DESKTOP_COMMIT,
        "required_core_tree": CORE_TREE,
        **check_plans(root),
        "candidate": check_core(args.core.resolve(strict=True)) if args.core else None,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
