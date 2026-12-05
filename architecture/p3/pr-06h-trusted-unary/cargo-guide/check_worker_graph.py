#!/usr/bin/env python3
"""Check Cargo 1.95 Linux fixture metadata and exact lock closure without building."""
import hashlib
import json
import sys
import tomllib
from pathlib import Path

CORE_LOCK = "a97fb2ee97e7be660e3bfaff0f7480d9e7605500dad3981ac2319fb316a699bd"
WORKER_LOCK = "2e0e216ebede928b471c0c35d295793ddea91d6bdb851e9de588c00fcaed04c0"
WORKER = "proteus-06h-integer-span-fixture"
SDK = "proteus-module-sdk"
PROTOCOL = "proteus-module-protocol"


def require(ok, reason):
    if not ok:
        raise SystemExit(f"06h worker preflight refused: {reason}")


def lock(path, digest):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f"unexpected lock digest: {path}")
    return tomllib.loads(data.decode())["package"]


def registry(entries):
    rows = {(p["name"], p["version"], p["source"], p.get("checksum"))
            for p in entries if "source" in p}
    require(all(s.startswith("registry+") and h for _, _, s, h in rows),
            "unsealed external dependency")
    return rows


core, worker, graph = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
require(worker.parent == core.parent and core.name == "core"
        and worker.name == "integer-span-worker", "not a disposable sibling pair")
core_lock = lock(core / "Cargo.lock", CORE_LOCK)
fixture_lock = lock(worker / "Cargo.lock", WORKER_LOCK)
external = registry(fixture_lock)
require(len(fixture_lock) == 150 and len(external) == 142
        and external <= registry(core_lock), "worker lock is not the frozen Core subset")

doc = json.loads(graph.read_bytes())
require(Path(doc["workspace_root"]) == worker, "unexpected worker workspace")
packages = doc["packages"]
nodes = {x["id"]: x for x in doc["resolve"]["nodes"]}


def package(name, manifest):
    found = [x for x in packages if x["name"] == name]
    require(len(found) == 1 and found[0]["source"] is None
            and Path(found[0]["manifest_path"]) == manifest, f"not the pinned local {name}")
    return found[0]["id"]


root = package(WORKER, worker / "Cargo.toml")
sdk = package(SDK, core / "crates" / SDK / "Cargo.toml")
protocol = package(PROTOCOL, core / "crates" / PROTOCOL / "Cargo.toml")
require(doc["workspace_members"] == [root] and doc["resolve"]["root"] == root,
        "unexpected fixture workspace root")
require(sdk in nodes[root]["dependencies"] and protocol in nodes[sdk]["dependencies"]
        and not nodes[sdk]["features"] and not nodes[protocol]["features"],
        "unexpected SDK/Protocol edge or enabled features")
require(len(packages) == 97 and sum(p["source"] is None for p in packages) == 8
        and not any(p["name"] in {"proteus-core", "proteus-process-host"} for p in packages),
        "unexpected Linux fixture closure")
print("06h offline graph passed: 97 packages, 8 local, 142 external lock entries")
