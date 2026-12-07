#!/usr/bin/env python3
"""Opt-in profile discovery for the packaged SQLite memory worker, sandbox only."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile


TOOLS = {"remember_fact", "recall_memory"}
EXPECTED_HOST_METHODS = {
    "tool.publish_terminal",
    "host.model.complete",
    "host.tools.execute",
    "host.conversation.read",
    "host.conversation.snapshot",
}


def require(condition, why):
    if not condition:
        raise RuntimeError(why)


def binary(path, digest):
    path = path.resolve(strict=True)
    with path.open("rb") as handle:
        got = hashlib.file_digest(handle, "sha256").hexdigest()
    require(got == digest.lower(), f"{path}: expected SHA-256 {digest}; got {got}")
    return path


def write_profile(root, worker, label):
    state = root / f"owner-{label}-v1"
    state.mkdir(mode=0o700)
    db = state / "facts.sqlite"
    profile = root / f"profile-{label}.json"
    profile.write_text(json.dumps({
        "profile": {"name": f"pr13-memory-owner-{label}"},
        "active_provider": None,
        "providers": {},
        "tools": {"enabled": sorted(TOOLS)},
        "agent_control": {"surface": "none"},
        "components": {"memory_owner": {
            "command": str(worker),
            "cwd": str(state),
            "sandbox": {
                "mode": "restricted", "read_only": [], "read_write": [str(state)],
                "network": False, "read_executable": True,
            },
            "exports": {"tool": {"sqlite_memory": {}}},
        }},
        "module_config": {"tool": {"sqlite_memory": {"path": str(db)}}},
    }, indent=2) + "\n", encoding="utf-8")
    return profile, state, db


def invoke(argv, cwd, env, report_path):
    p = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=15)
    report_path.write_text(json.dumps({
        "returncode": p.returncode, "stdout": p.stdout, "stderr": p.stderr,
    }, indent=2) + "\n", encoding="utf-8")
    return p


def inspect_plan(result, worker, profile):
    require(result.returncode == 0, f"{profile.name}: profile parse/plan failed")
    plan = json.loads(result.stdout)
    require(plan["model"] is None and plan["permission_mode"] == "normal", "unexpected authority")
    require(plan["tools"]["mcp_servers"] == [] and set(plan["tools"]["requested"]) == TOOLS,
            "unexpected tool registrations")
    [component] = plan["components"]
    [export] = component["exports"]
    require(component["id"] == "memory_owner" and component["command"] == str(worker)
            and export["slot"] == "tool" and export["module_id"] == "sqlite_memory"
            and export["contract_version"] == "v7" and export["use_state"] == "included"
            and set(export["host_methods"]) == EXPECTED_HOST_METHODS,
            "wrong package, export, version, or callback authority")


def snapshot(db):
    require(db.is_file(), "worker did not create its configured SQLite path")
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        require(conn.execute("SELECT count(*) FROM memory_items").fetchone() == (0,),
                "discovery wrote a memory item")
    return hashlib.sha256(db.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--core-sha256", required=True)
    parser.add_argument("--worker", type=Path, required=True)
    parser.add_argument("--worker-sha256", required=True)
    args = parser.parse_args()
    core = binary(args.core, args.core_sha256)
    worker = binary(args.worker, args.worker_sha256)
    root = Path(tempfile.mkdtemp(prefix="execution-", dir=Path(__file__).resolve().parent))
    home, workspace = root / "home", root / "workspace"
    home.mkdir(mode=0o700)
    workspace.mkdir(mode=0o700)
    env = {"PATH": os.defpath, "HOME": str(home), "XDG_CONFIG_HOME": str(home),
           "XDG_DATA_HOME": str(home), "LANG": "C.UTF-8"}
    a, b = (write_profile(root, worker, label) for label in ("a", "b"))
    require(a[1] != b[1] and workspace not in a[1].parents and workspace not in b[1].parents,
            "state roots overlap")
    prefixes = []
    for label, (profile, _state, _db) in zip(("a", "b"), (a, b)):
        prefix = [str(core), "--config", str(profile), "--cwd", str(workspace)]
        inspect_plan(invoke(prefix + ["inspect", "plan", "--format", "json"], workspace, env,
                            root / f"plan-{label}.json"), worker, profile)
        prefixes.append(prefix)
    require(not a[2].exists() and not b[2].exists(), "static plan itself materialized state")
    for i, (label, prefix, (_profile, state, db)) in enumerate(
            zip(("a", "b"), prefixes, (a, b))):
        result = invoke(prefix + ["tools", "list"], workspace, env, root / f"discover-{label}.json")
        if result.returncode != 0:
            # Diagnosis only: no payload exists, nothing can launch or write
            # application state. Never retry the worker trusted or with network.
            diagnosis = invoke([
                "/usr/bin/bwrap", "--unshare-all", "--unshare-user", "--disable-userns",
                "--cap-drop", "ALL", "--die-with-parent", "--bind", str(state), "/probe",
                "--", "/probe/no-payload",
            ], workspace, env, root / "namespace-diagnostic.json")
            require(not db.exists(), "discovery failed after creating memory state")
            print(json.dumps({"status": "restricted-discovery-failed", "plans": 2,
                              "owner": label, "returncode": result.returncode,
                              "namespace_diagnostic": diagnosis.stderr.strip(),
                              "fallback_used": False, "receipt_directory": str(root)}))
            return 2
        require(all(name in result.stdout for name in TOOLS), "configured memory tools absent")
        if i == 0:
            before = snapshot(db)
            require(not b[2].exists(), "first discovery created second owner's state")
        else:
            snapshot(db)
            require(snapshot(a[2]) == before, "second discovery changed first owner's state")
    require(not list(workspace.iterdir()), "discovery modified the synthetic workspace")
    print(json.dumps({"status": "pass", "plans": 2, "restricted_discoveries": 2,
                      "memory_items_written": 0, "fallback_used": False,
                      "receipt_directory": str(root)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
