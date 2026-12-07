"""Two actual cold writer generations on the same exact E2d67 installed pair."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "pr11e2e67-acceptance/continue-confirmed.py"
CORE = ROOT / "pr11e2e67-build"
WORKER = ROOT / "pr11e2e66-build"
FEATURES = [
    "private-conversation", "private-installed-diagnosis",
    "private-installed-worker-pin", "private-pinned-installed-writer",
]
PINS = {
    DRIVER: "bbfb76face01bbae6380116e4ffa13565bc10c60cbc16682b510da2aafcd9f24",
    CORE / "core.json": "aef093812c3580c7ae50c37cb53ba420c4d0efa3d39acdc660b4bb9836a0400c",
    WORKER / "modules.json": "2e1c5854a3771c0ca9d9147f93f27a3675908c4f3afed03598293ae504dfd79b",
    CORE / "core.elf.zst": "d2290e9020706f4890418a9d8ca251f855b4eea493f7e2efa306d9c2f5ff9395",
    WORKER / "modules.elf.zst": "49a7cd8a2ed4bf13610a7307ea174359e26268da3d0144f7c516f78fbad0de10",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load():
    for path, expected in PINS.items():
        with path.open("rb") as file:
            require(hashlib.file_digest(file, "sha256").hexdigest() == expected,
                    f"pinned input differs: {path.name}")
    spec = importlib.util.spec_from_file_location("e67", DRIVER)
    e67 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e67)
    e66, e65, e63, up = e67.load()
    inputs = SimpleNamespace(
        core_feature=FEATURES, core_receipt=CORE / "core.json",
        core_tree="bcea86bebf5d3b9e0e550e3d739bf8f0484b2467",
        worker_receipt=WORKER / "modules.json",
        worker_tree="d4208992d4efcbee7f935faac3b03af29bff5df8",
        worker_pin=CORE / "controlled-bench-approved-worker.json",
        writer_descriptor=CORE / "controlled-bench-approved-descriptor.json",
    )
    pair = e67.build_inputs(e66, e63, inputs)
    return e67, e66, e65, e63, up, pair


def case(e67, e65, e63, up, release, lane):
    group = lane["group"]
    original = lane["visible"]
    rows, snap = original, lane["snapshot"]
    state = snap[0]["current"]
    require(state == {"history_revision": 4, "session_seq": 2} and len(rows) == 6,
            "expected confirmed six-message seed")
    sizes, heads, terms, ids = [len(rows)], [state], [], []
    for num in (1, 2, 3):
        with e67.listener(up, release, group) as (port, token, core, workers):
            # The context manager reaps the old Core and its worker before
            # starting this generation; do not count HTTP reconnect as restart.
            new_ids = {core.pid, *workers}
            require(len(new_ids) == 2 and all(new_ids.isdisjoint(pair) for pair in ids),
                    "an earlier Core or worker PID was reused")
            ids.append(new_ids)
            e67.check_view(e65, lane, port, token, rows, snap)
            e67.check_stock(e65, up, lane, snap)
            require(e67.durable(e63, up, lane, state["session_seq"]) == snap,
                    "cold startup rewrote committed state")
            if num <= 2:
                old_head = state
                rows, snap = e67.successor(up, e65, e63, lane, port, token, rows, snap,
                                           f"generation-{num}")
                state = snap[0]["current"]
                require(state == {"session_seq": old_head["session_seq"] + 1,
                                  "history_revision": old_head["history_revision"] + 1}
                        and snap[0]["predecessor"] == old_head and rows[:6] == original,
                        "the independently stored successor did not preserve its predecessor")
                terms.append(snap[0]["record_sha256"])
                # A different, well-formed request ID: test one-turn capacity,
                # not accidental rejection by duplicate-request detection.
                text = f"{lane['backend']}-over-budget-{num}"
                reply = e65.request(port, token, "/send", dict(
                    id=text, text=text, session_dir=str(group[3])))
                require(reply.get("id") == text and reply.get("ok") is False
                        and "reopened before another Turn" in str(reply.get("error", "")),
                        "same-generation second send did not produce the pinned budget rejection")
            e67.check_view(e65, lane, port, token, rows, snap)
            require(e67.durable(e63, up, lane, state["session_seq"]) == snap,
                    "extra append, reopen or read changed confirmed durable state")
        e67.check_stock(e65, up, lane, snap)
        require(e67.durable(e63, up, lane, state["session_seq"]) == snap,
                "stopping the actual worker changed confirmed state")
        sizes.append(len(rows))
        heads.append(state)
    require(sizes == [6, 8, 10, 10] and len(set(terms)) == 2,
            "expected exactly two distinct confirmed turns")
    return dict(backend=lane["backend"], messages=sizes, heads=heads,
                successor_hashes=terms, reaped_distinct_core_and_worker_pairs=3,
                over_budget_send_refusals=2, donor_custody_and_neighbor_unchanged=True)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    mode = args.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-inputs", action="store_true")
    mode.add_argument("--disposable-native-continuation", action="store_true")
    opts = args.parse_args()
    e67, e66, e65, e63, up, (core, worker, descriptor) = load()
    seed = []
    for lane, binary, tree, digest in e66.SEED_BUILDS:
        receipt = e66.SEED / (lane + ".json")
        require(e66.sha(receipt) == digest, "old seeding receipt changed")
        seed.append(e63.build(up, receipt, binary, tree))
    reference = up.h.pinned(ROOT, *up.h.REFERENCE)
    if opts.check_inputs:
        print(json.dumps(dict(inputs_verified=True, core=core["sha256"], worker=worker["sha256"])))
        return
    floor = e63.FLOOR
    require(os.path.samefile("/proc/self/fd/9", ROOT / "native.lock"),
            "parent must retain the shared stand lock throughout the run")
    require(shutil.disk_usage(ROOT).free > floor and shutil.disk_usage("/tmp").free >
            floor + (32 << 20) + max(sum(r["bytes"] for r in seed),
                                      core["bytes"] + worker["bytes"]),
            "reserve more space above the 2 GiB floor before running")
    results = []
    mask = os.umask(0o077)
    try:
        with e66.isolated_root() as root:
            home = root / "runtime"
            (home / "state/session-cutover-v1").mkdir(parents=True)
            archives = [e66.SEED / (lane + ".elf.zst") for lane, *_ in e66.SEED_BUILDS]
            old = e66.install_pair(e63, up, home, "20261207T100000Z-1", seed, archives)
            lanes = []
            for name in ("jsonl", "sqlite"):
                lane = e65.prepare_history(e63, up, root, old, name, reference)
                profile = json.loads(lane["group"][1].read_text())
                require(profile["components"][descriptor["component_id"]] == descriptor["component"],
                        "profile differs from build-approved descriptor; no fallback")
                lane["publication"] = lane["leaf"] / "custody/prepared-selection-v1.json"
                lane["publication_sha"] = e66.sha(lane["publication"])
                e67.prepare_neighbor(e66, up, old, lane)
                lanes.append(lane)
            custody = {lane["leaf"].name for lane in lanes}
            require(len(custody) == 2, "two independent custody records required")
            up.d.reap_descendants()
            shutil.rmtree(old)  # only the disposable seed release, never a user installation
            require(shutil.disk_usage("/tmp").free > floor + (16 << 20) + core["bytes"] + worker["bytes"],
                    "insufficient disk space after seeding")
            release = e66.install_pair(e63, up, home, "20261207T100100Z-2", (core, worker),
                                       (CORE / "core.elf.zst", WORKER / "modules.elf.zst"))
            for lane in lanes:
                lane["custody_entries"] = custody
                results.append(case(e67, e65, e63, up, release, lane))
    finally:
        os.umask(mask)
    print(json.dumps(dict(results=results, measured_core=core["sha256"],
                          measured_worker=worker["sha256"], local_reference_model=True,
                          graceful_shutdown_verified=False, shipping_sandbox_verified=False,
                          production_default_changed=False), sort_keys=True))


if __name__ == "__main__":
    main()
