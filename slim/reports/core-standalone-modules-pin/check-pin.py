"""Python 3.11+, git. Read the patched Core repositories.json and committed source metadata. No builds."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib


def read(repo, rev, path):
    return subprocess.check_output(
        ["git", "-C", repo, "show", f"{rev}:{path}"],
        text=True, env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="file"),
    )


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


if len(sys.argv) != 3:
    raise SystemExit("usage: python3 check-pin.py PATH_TO_CORE PATH_TO_MODULES")

core, modules = map(Path, sys.argv[1:])
host = "469b7e632b8c28f3151e50ee3928b2a48dfa3ae3"
rev = json.loads((core / "repositories.json").read_text())["modules"]["rev"]
require(len(rev) == 40 and all(c in "0123456789abcdef" for c in rev), "expected a full SHA")
worker = "components/session-storage-module/"
entry = json.loads(read(modules, rev, worker + "exports.json"))["session_storage"]
selected = tomllib.loads(read(core, host, "configs/config.toml"))["modules"]["session_storage"]
require(entry == [selected] == ["conversation"], f"profile selects {selected}; worker exports {entry}")
require('if binding.module_id != "conversation"' in read(modules, rev, worker + "src/main.rs"),
        "check the binding implementation")
fixture = read(modules, rev, "components/process-module/src/test_storage.rs")
require(all(f'"{key}" => BackendKind::' in fixture for key in ("jsonl", "sqlite")),
        "reference fixture is missing a physical journal")

origin = "https://github.com/Proteus-harness/Proteus-core.git"
workspace = tomllib.loads(read(modules, rev, "Cargo.toml"))["workspace"]
deps = {k: v["rev"] for k, v in workspace["dependencies"].items()
        if isinstance(v, dict) and v.get("git") == origin}
require(len(deps) == 6 and set(deps.values()) == {host}, "unexpected host dependencies")
lock = tomllib.loads(read(modules, rev, "Cargo.lock"))["package"]
sources = [p for p in lock if origin in p.get("source", "")]
require({p["source"] for p in sources} == {f"git+{origin}?rev={host}#{host}"}, "wrong lock source")
crates = tomllib.loads(read(core, host, "Cargo.toml"))["workspace"]["members"]
versions = [tomllib.loads(read(core, host, path + "/Cargo.toml"))["package"] for path in crates]
require(sorted((p["name"], p["version"]) for p in sources) ==
        sorted((p["name"], p["version"]) for p in versions), "lock does not match Core manifests")
print(f"{rev}: {selected}; JSONL/SQLite reference; {len(deps)} dependencies, {len(sources)} locked crates")
