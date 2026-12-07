#!/usr/bin/env python3
"""Compare checked-in Rust SDK source dependencies, not compiled compatibility."""
import argparse
from collections import defaultdict
import json
import os
import posixpath
import re
import subprocess
import sys
import tomllib

CORE_URL = "https://github.com/Proteus-harness/Proteus-core.git"
KINDS = ("dependencies", "build-dependencies", "dev-dependencies")
CARGO_CONFIGS = (".cargo/config", ".cargo/config.toml")
ROOT_INPUTS = ("Cargo.toml", "Cargo.lock", "rust-toolchain", "rust-toolchain.toml", *CARGO_CONFIGS)
GIT_ENV = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
GIT_ENV.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_OPTIONAL_LOCKS="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)


def git(repo, *args, missing=False):
    result = subprocess.run(["git", "-C", repo, *args], env=GIT_ENV,
                            check=False, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        if missing:
            return None
        raise ValueError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout.rstrip("\n")


def oid(repo, ref, missing=False):
    return git(repo, "rev-parse", "--verify", "--end-of-options", ref, missing=missing)


def toml(repo, tree, path):
    return tomllib.loads(git(repo, "show", f"{tree}:{path}"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def exact_repo_root(repo):
    bare = git(repo, "rev-parse", "--is-bare-repository") == "true"
    root = git(repo, "rev-parse", "--absolute-git-dir" if bare else "--show-toplevel")
    require(os.path.realpath(repo) == os.path.realpath(root),
            "supply the repository root, not a nested path")


def edges(manifest, workspace):
    tables = [("", manifest)]
    tables += [(f"target.{target}.", table) for target, table in manifest.get("target", {}).items()]
    for prefix, table in tables:
        for kind in KINDS:
            for alias, spec in table.get(kind, {}).items():
                inherited = isinstance(spec, dict) and spec.get("workspace") is True
                if inherited:
                    spec = workspace[alias]
                spec = spec if isinstance(spec, dict) else {}
                yield kind, prefix + kind, spec.get("package", alias), spec, inherited


def source(name, dir_, repo, tree):
    crate = toml(repo, tree, f"{dir_}/Cargo.toml")["package"]
    require(crate["name"] == name, f"{tree}: unexpected name for {dir_}")
    return {"path": dir_, "version": crate["version"], "tree": oid(repo, f"{tree}:{dir_}")}


def run(args):
    modules, core = args.modules_repo, args.core_repo
    for repo in (modules, core):
        exact_repo_root(repo)
    mt = oid(modules, f"{args.modules_rev}^{{tree}}")
    mroot = toml(modules, mt, "Cargo.toml")
    mdeps = mroot["workspace"]["dependencies"]
    declared = {spec.get("package", alias): spec
                for alias, spec in mdeps.items()
                if isinstance(spec, dict) and spec.get("git") == CORE_URL}
    pins = {spec.get("rev") for spec in declared.values()}
    require(len(pins) == 1, "expected one Core SDK rev in Modules workspace dependencies")
    pin = next(iter(pins))
    require(isinstance(pin, str) and re.fullmatch(r"[0-9a-f]{40}", pin),
            "expected a complete locked Core Git commit")
    # Require a commit for the pin; a candidate may be an unpublished tree.
    require(git(core, "cat-file", "-t", pin) == "commit", "Core pin is not a commit")
    ct = oid(core, f"{pin}^{{tree}}")
    lock = toml(modules, mt, "Cargo.lock")
    locked = [item for item in lock["package"]
              if item.get("source", "").startswith(f"git+{CORE_URL}")]
    require(len(locked) == len(declared) and {i["name"] for i in locked} == set(declared)
            and all(i["source"] == f"git+{CORE_URL}?rev={pin}#{pin}" for i in locked),
            "Modules manifest and lock do not select the same Core crates/revision")
    configs = [toml(modules, mt, path) for path in CARGO_CONFIGS
               if oid(modules, f"{mt}:{path}", missing=True)]
    require(not any(section in toml_data for toml_data in (mroot, *configs)
                    for section in ("patch", "replace", "source")),
            "Modules source overrides require manual review")

    mfiles = [path for path in git(modules, "ls-tree", "-rz", "--name-only", mt).split("\0")
              if posixpath.basename(path) == "Cargo.toml"]
    workspace_files = {f"{member}/Cargo.toml" for member in mroot["workspace"]["members"]}
    require(workspace_files <= set(mfiles), "missing or nonliteral Modules workspace members")
    workspace_files.add("Cargo.toml")
    refs = defaultdict(list)
    seeds = set()
    excluded = []
    for path in sorted(mfiles):
        manifest = toml(modules, mt, path)
        if path not in workspace_files:
            require(posixpath.dirname(path) in mroot["workspace"].get("exclude", [])
                    or "workspace" in manifest, f"{path}: unexplained nonmember manifest")
            excluded.append({"manifest": path,
                             "reason": ("separate workspace" if "workspace" in manifest
                                        else "explicit workspace.exclude"),
                             "core_edges": [
                                 {"section": section, "package": name,
                                  **{key: spec[key] for key in ("path", "rev") if key in spec}}
                                 for _, section, name, spec, _ in edges(
                                     manifest, manifest.get("workspace", {}).get("dependencies", {}))
                                 if name in declared]})
            continue
        for kind, section, name, spec, inherited in edges(manifest, mdeps):
            if "path" in spec:
                parent = "" if inherited else posixpath.dirname(path)
                member_path = posixpath.normpath(posixpath.join(parent, spec["path"], "Cargo.toml"))
                require(member_path in workspace_files,
                        f"{path}: path dependency outside Modules release workspace: {member_path}")
            if name in declared:
                require(spec.get("git") == CORE_URL,
                        f"{path}: expected Core source for {name}")
            if spec.get("git") != CORE_URL:
                continue
            require(name in declared and spec.get("rev") == pin,
                    f"{path}: unaccounted Core dependency {name}")
            refs[name].append({"manifest": path, "section": section})
            if kind != "dev-dependencies":
                seeds.add(name)

    croot = toml(core, ct, "Cargo.toml").get("workspace", {})
    cdeps = croot.get("dependencies", {})
    # Traverse checked-in path dependencies of the pinned Core workspace conservatively:
    # optional and conditional normal/build edges are kept; dev edges are ignored.
    cpaths = {toml(core, ct, f"{dir_}/Cargo.toml")["package"]["name"]: dir_
              for dir_ in croot["members"]}
    production = set()
    todo = list(seeds)
    while todo:
        name = todo.pop()
        if name in production:
            continue
        production.add(name)
        dir_ = cpaths[name]
        for kind, _, child, spec, inherited in edges(toml(core, ct, f"{dir_}/Cargo.toml"), cdeps):
            if kind == "dev-dependencies" or "path" not in spec:
                continue
            # Inherited workspace paths are relative to the workspace root in Cargo.
            relative = posixpath.normpath(posixpath.join("" if inherited else dir_, spec["path"]))
            require(cpaths.get(child) == relative, f"{name}: unaccounted workspace path {relative}")
            todo.append(child)
    require(production, "expected at least one ordinary production Core dependency")
    projected = production | set(declared)
    base = {name: source(name, cpaths[name], core, ct) for name in sorted(projected)}
    require(all(i["version"] == base[i["name"]]["version"] for i in locked),
            "Modules lock version differs from the pinned source manifest")

    findings = {}
    for name, record in base.items():
        category = ("production_closure" if name in production
                    else ("dev_only" if refs[name] else "unused"))
        findings[name] = {**record, "classification": category, "modules_direct": refs[name]}
    root_ids = {path: oid(core, f"{ct}:{path}", missing=True) for path in ROOT_INPUTS}
    candidates = []
    for ref in args.candidate:
        tree = oid(core, f"{ref}^{{tree}}")
        roots = {path: oid(core, f"{tree}:{path}", missing=True) for path in ROOT_INPUTS}
        delta = []
        packages = {}
        for name, prior in base.items():
            dir_ = prior["path"]
            ident = oid(core, f"{tree}:{dir_}", missing=True)
            candidate = source(name, dir_, core, tree) if ident else None
            same = candidate == prior
            packages[name] = {"version": candidate["version"] if candidate else None,
                              "tree": ident, "identical_to_pin": same}
            if not same and name in production:
                delta.append(dir_)
        delta += [path for path in ROOT_INPUTS if root_ids[path] != roots[path]]
        candidates.append({"candidate_tree": tree, "core_workspace_inputs": roots,
                           "packages": packages, "production_projection_mismatch": sorted(delta)})
    passed = all(not row["production_projection_mismatch"] for row in candidates)
    return {"schema_version": 1, "status": "same_projection" if passed else "projection_differs",
            "scope": "checked-in Rust source projection only; no Cargo resolution, build, or runtime",
            "modules_tree": mt, "modules_manifests_scanned": len(mfiles),
            "modules_workspace_manifests": len(workspace_files), "nonmember_manifests": excluded,
            "modules_manifest_blob": oid(modules, f"{mt}:Cargo.toml"),
            "modules_lock_blob": oid(modules, f"{mt}:Cargo.lock"),
            "core_sdk_pin": pin, "core_sdk_pin_tree": ct, "core_workspace_inputs": root_ids,
            "pinned_packages": findings, "candidates": candidates}, passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modules-repo", required=True)
    parser.add_argument("--modules-rev", required=True)
    parser.add_argument("--core-repo", required=True)
    parser.add_argument("--candidate", required=True, action="append")
    try:
        report, passed = run(parser.parse_args())
    except (KeyError, ValueError, OSError) as error:
        print(f"invalid/unavailable source projection: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
