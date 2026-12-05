#!/usr/bin/env python3
"""Check the exact Linux Cargo metadata delta for 06a -> 06e with Modules 06d."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tomllib

MODEL = "proteus-model-contracts"
CONTRACTS = "proteus-contracts"
PIN_A = "2d1b81871b76399b3cd9194db5dfcb33042f958d6e348260c5ad93a1e4e05e76"
PIN_E = "f86471bcb206624eee795a33e27dcbf2cc0b21844753ee7580a40bef4395ec0a"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def indexed(seq, key):
    result = {key(item): item for item in seq}
    need(len(result) == len(seq), "duplicate identifier")
    return result


def without(mapping, key):
    return {k: v for k, v in mapping.items() if k != key}


def remove_one(seq, match):
    out = [entry for entry in seq if not match(entry)]
    need(len(out) + 1 == len(seq), "expected exactly one inserted edge")
    return out


def verify_metadata(a, b, scratch):
    need(a["version"] == 1 and b["version"] == 1, "unsupported Cargo metadata schema")
    need(without(without(a, "packages"), "resolve") == without(without(b, "packages"), "resolve"),
         "metadata workspace or target changed")
    for doc in (a, b):
        target = str(scratch / "target-modules")
        need(doc["workspace_root"] == str(scratch / "modules") and
             doc["target_directory"] == target and doc.get("build_directory", target) == target,
             "wrong metadata checkout or target")
    pa = indexed(a["packages"], lambda p: p["id"])
    pb = indexed(b["packages"], lambda p: p["id"])
    new_pkgs = set(pb) - set(pa)
    need(len(new_pkgs) == 1 and set(pa) <= set(pb), "unexpected new or removed package")
    new_id = next(iter(new_pkgs))
    new_pkg = pb.pop(new_id)
    need(new_pkg["name"] == MODEL and new_pkg["source"] is None and
         new_pkg["manifest_path"] == str(scratch / "core" / "crates" / MODEL / "Cargo.toml") and
         [p["name"] for p in new_pkg["dependencies"]] == ["serde"],
         "new package is not the expected local serde-only crate")
    parent_path = str(scratch / "core" / "crates" / CONTRACTS / "Cargo.toml")
    parent_ids = [i for i, p in pa.items() if p["name"] == CONTRACTS and p["source"] is None and
                  p["manifest_path"] == parent_path]
    need(len(parent_ids) == 1, "missing local Contracts parent")
    parent = parent_ids[0]
    pb[parent]["dependencies"] = remove_one(pb[parent]["dependencies"], lambda d: d["name"] == MODEL)
    need(pa == pb, "other package metadata changed")

    ra, rb = a["resolve"], b["resolve"]
    need(without(ra, "nodes") == without(rb, "nodes"), "resolution root changed")
    na = indexed(ra["nodes"], lambda n: n["id"])
    nb = indexed(rb["nodes"], lambda n: n["id"])
    need(set(nb) - set(na) == {new_id} and set(na) <= set(nb), "unexpected resolve nodes")
    new_node = nb.pop(new_id)
    deps = new_node["dependencies"]
    need(len(deps) == 1 and pa[deps[0]]["name"] == "serde", "new crate resolves to something other than serde")
    nb[parent]["dependencies"] = remove_one(nb[parent]["dependencies"], lambda i: i == new_id)
    nb[parent]["deps"] = remove_one(nb[parent]["deps"], lambda d: d["pkg"] == new_id)
    need(na == nb, "other resolver nodes, edges or features changed")
    return [len(pa), len(pa) + 1]


def verify_lock(a, b):
    need([sha256(a).hexdigest(), sha256(b).hexdigest()] == [PIN_A, PIN_E], "unexpected lockfile bytes")
    a, b = (tomllib.loads(data.decode()) for data in (a, b))
    need(without(a, "package") == without(b, "package"), "lockfile header changed")
    key = lambda p: (p["name"], p["version"], p.get("source"))
    la, lb = (indexed(doc["package"], key) for doc in (a, b))
    model = (MODEL, "0.1.0-alpha.2", None)
    parent = (CONTRACTS, "0.1.0-alpha.2", None)
    need(set(lb) - set(la) == {model} and set(la) <= set(lb) and
         lb.pop(model)["dependencies"] == ["serde"], "unexpected lockfile package change")
    lb[parent]["dependencies"] = remove_one(lb[parent]["dependencies"], lambda d: d == MODEL)
    need(la == lb, "other Cargo.lock entries changed")
    return [len(la), len(la) + 1], sum(p.get("source", "").startswith("registry+") for p in la.values())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("scratch", "before-json", "after-json", "before-lock", "after-lock"):
        p.add_argument("--" + name, required=True, type=Path)
    a = p.parse_args()
    try:
        metadata = verify_metadata(json.loads(a.before_json.read_bytes()), json.loads(a.after_json.read_bytes()),
                                   a.scratch.resolve(strict=True))
        counts, registry = verify_lock(a.before_lock.read_bytes(), a.after_lock.read_bytes())
        print(json.dumps({"metadata_packages": metadata, "lock_packages": counts,
                          "exact_registry_lock_records": registry, "new_local_package": MODEL,
                          "only_new_incoming_edge_from": CONTRACTS,
                          "only_new_outgoing_edge_to": "serde"}, indent=2))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        p.exit(1, f"Cargo delta refused: {exc}\n")


if __name__ == "__main__":
    main()
