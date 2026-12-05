#!/usr/bin/env python3
"""Reproduce the 06d Plan source pair in disposable Linux checkouts. Never runs Cargo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import types

CORE0, CORE = "9625403345a8c47dd06a4f62945102ddbae35401", "5a379cca4edc236a2994a8ce2c8294b00237d513"
MOD0, MOD = "577802b1cde365cfd66a755b64bc67ef6e8ba1e3", "1680d0ffcf30479de9b825630d52ab02dbe1e39c"
SERIES = "f1e738d2e65662de5708b312f714da5639d651896ab4d2330b8fdc008d11c728"
PLAN = "proteus-plan-tool-module"
PREPARED_LOCK = "2d1b81871b76399b3cd9194db5dfcb33042f958d6e348260c5ad93a1e4e05e76"


def need(test, message):
    if not test:
        raise ValueError(message)


def shared(root, rel, digest):
    src = (root / rel).resolve(strict=True)
    need(src.is_relative_to(root), "helper outside the patch repository")
    data = src.read_bytes()
    need(hashlib.sha256(data).hexdigest() == digest, "unexpected helper bytes: " + rel)
    m = types.ModuleType("_sealed_architecture_helper")
    m.__file__ = str(src)
    exec(compile(data, str(src), "exec"), m.__dict__)
    return m


def check_plan(doc, root, core, modules, b):
    need(doc.get("version") == 1 and doc["workspace_root"] == str(modules), "wrong Modules metadata")
    target = str(root / "target-modules")
    need(doc["target_directory"] == target and doc.get("build_directory", target) == target,
         "wrong Cargo target directory")
    packages = doc["packages"]
    nodes = {x["id"]: x for x in doc["resolve"]["nodes"]}

    def local(name, manifest):
        matches = [x for x in packages if x["name"] == name]
        need(len(matches) == 1 and matches[0]["source"] is None and
             matches[0]["manifest_path"] == str(manifest) and matches[0]["id"] in nodes,
             "missing, duplicate or nonlocal package: " + name)
        return matches[0]["id"]

    ids = {name: local(name, core / "crates" / name / "Cargo.toml")
           for name in (*b.LOCAL_PACKAGES, "proteus-content-types")}
    plan = local(PLAN, modules / "components/plan-tool-module/Cargo.toml")
    impl = local("plan-tool", modules / "tool/plan-tool/Cargo.toml")
    runtime = local("proteus-module-runtime", modules / "components/module-runtime/Cargo.toml")
    deps = lambda i: {d["pkg"] for d in nodes[i]["deps"]}
    need(plan in doc["workspace_members"] and
         {impl, runtime, ids["proteus-module-sdk"]} <= deps(plan) and
         {ids["proteus-contracts"], ids["proteus-module-sdk"]} <= deps(runtime) and
         ids["proteus-content-types"] in deps(ids["proteus-contracts"]),
         "the actual Plan dependency path does not match 06d")
    return len(ids)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=["advance", "prepare", "metadata"])
    p.add_argument("--patch-root", type=Path, required=True)
    p.add_argument("--scratch", type=Path, required=True)
    p.add_argument("--apply", action="store_true", help="advance or redirect; omitted means only check")
    p.add_argument("--json", type=Path, help="Cargo metadata for the prepared pair (metadata step only)")
    a = p.parse_args()
    root, patch = a.scratch.resolve(strict=True), a.patch_root.resolve(strict=True)
    need(a.json is not None if a.step == "metadata" else a.json is None, "--json only for metadata")
    need(not (a.step == "metadata" and a.apply), "metadata is read-only")
    b = shared(patch, "architecture/p2/pr-05e-reproduce/prepare_cargo_05e.py",
               "112a21d284bc640568f1da68df745434869f81ba9d78c30059d90422980a6735")
    b.Refusal = ValueError  # keep the base helper's rejection reason in this CLI
    core, modules = b.source_pair(root, "core", "modules")
    for repo in (core, modules):
        need(not (repo.is_relative_to(patch) or patch.is_relative_to(repo)),
             "patch repository and Core/Modules checkouts must be independent")
    if a.step == "advance":
        b.verify_checkout(core, CORE0)
        b.verify_checkout(modules, MOD0)
        g = shared(patch, "architecture/p2/pr-05m-quickstart/advance_05m.py",
                   "ac362272e59fdf918d564fe61332a0836a9e869ef7715d5c87b1f6bed30cf902")
        g.__file__ = str(Path(__file__).resolve())  # its series.tsv is next to this wrapper
        g.PIN, g.TREES = SERIES, {"core": (CORE0, CORE, 2), "modules": (MOD0, MOD, 4)}
        sys.argv = [g.__file__, "--core", str(core), "--modules", str(modules),
                    "--patch-root", str(patch), "--scratch", str(root)] + (["--apply"] if a.apply else [])
        g.main()
        return
    b.verify_checkout(core, CORE)
    original = b.git(modules, "show", MOD + ":Cargo.toml")
    redirect = b.redirected_manifest(original, core)
    if a.step == "prepare":
        for target in ("target-core", "target-modules"):
            need(not os.path.lexists(root / target), "require unused target directories")
        b.verify_checkout(modules, MOD)
        if a.apply:
            b.replace_manifest(modules / "Cargo.toml", original, redirect)
        status = "prepared" if a.apply else "preflight-only"
    else:
        for target in ("target-core", "target-modules"):
            if os.path.lexists(root / target):
                b.secure_dir(root / target)
        b.verify_checkout(modules, MOD, redirected=redirect)
        checked = check_plan(json.loads(a.json.read_bytes()), root, core, modules, b)
        status = f"metadata-verified:{checked}-local-Core-packages"
    if a.step == "metadata":
        need(b.sha((modules / "Cargo.lock").read_bytes()) == PREPARED_LOCK,
             "the disposable Modules lock differs from the verified Cargo 1.95.0 resolution")
    print(json.dumps(dict(state=status, core_tree=CORE, modules_tree=MOD, direct_redirects=len(b.PINS),
                          manifest_before_sha256=b.sha(original), manifest_redirect_sha256=b.sha(redirect),
                          modules_lock_sha256=b.sha((modules / "Cargo.lock").read_bytes())), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError, RuntimeError) as exc:
        sys.exit("06d preparation refused: " + str(exc))
