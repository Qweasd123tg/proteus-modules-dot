"""Read-only installed diagnosis on generated JSONL/SQLite donors."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import stat
import shutil

HERE = Path(__file__).resolve().parent
W = HERE.parent
UP = W/"pr11e2e59-release-proof/upgrade.py"
assert hashlib.sha256(UP.read_bytes()).hexdigest() == "2cff07319ea288af241fb07ec854eebb4f7ac5e719f75d06ca382c419153ec78"
spec = importlib.util.spec_from_file_location("upgrade", UP)
up = importlib.util.module_from_spec(spec)
spec.loader.exec_module(up)
h, s, d, r, sha, require = up.h, up.s, up.d, up.r, up.sha, up.require

ORDINARY = '{"status":"ordinary"}\n'
PUBLISHED = '{"status":"published-donor-receiver-unchecked"}\n'
FLOOR = 2 << 30

def build(pin, kind, expected_tree):
    info = json.loads(pin.read_text())
    path = Path(info["path"])
    require(path.resolve(strict=True) == path and path.is_file() and os.access(path, os.X_OK),
            "receipt does not name an exact executable")
    require(path.name == kind and info["binary"] == kind
            and info["profile"]["test"] is False
            and "private-installed-" + ("e2d56" if kind == "proteus" else "fixture") in info["features"]
            and info["tree"] == expected_tree and path.stat().st_size == info["bytes"]
            and sha(path) == info["sha256"], "exact receipt mismatch")
    return path, info

def snapshot(root):
    """Canonical content and disposable diagnostic bytes, not file timestamps."""
    contents = {}
    for path in sorted(root.rglob("*")):
        name = str(path.relative_to(root))
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            contents[name] = ("symlink", os.readlink(path))
        elif stat.S_ISREG(mode):
            contents[name] = ("file", sha(path))
        elif stat.S_ISDIR(mode):
            contents[name] = ("directory",)
        else:
            raise RuntimeError("unexpected non-file in disposable scope")
    return contents

def leaf_for(runtime, group):
    work, cfg, _, slot, _ = group
    key = bytearray(b"proteus-installed-selection/v1\0")
    for part in (cfg.parent, work, slot.name):
        value = os.fsencode(part)
        key.extend(len(value).to_bytes(8, "little"))
        key.extend(value)
    return runtime/"state/session-cutover-v1"/hashlib.sha256(key).hexdigest()

def diag(release, group, expect):
    work, cfg, env, slot, sid = group
    env = dict(env, PATH=f"{release}/bin:/usr/bin:/bin")
    cmd, e, token = up.prior.live_http(release/"proteus", cfg, work, env, slot, sid, "diagnose")
    response = s["probe"]("same installed read-only donor diagnosis", cmd, work, e)
    d.reap_descendants()
    ok = response["stdout"] == expect and response["exit"] == 0 if expect else (
        response["exit"] == 1 and not response["stdout"].strip()
    )
    require(ok,
            "unexpected diagnostic result: " + response["stderr"][-1600:].replace(token, "<test token>"))
    return response["exit"]

def run_one(root, release, backend, refer):
    group, (journal, donor), rows = up.seed(root, release, backend, refer)
    work, cfg, env, slot, sid = group
    old_slots = set((cfg.parent/"sessions").rglob("session.json"))
    env = dict(env, PATH=f"{release}/bin:/usr/bin:/bin")
    with h.session(release/"proteus", cfg, work, env, release, None) as (rpc, p):
        rpc("send", text=f"{backend}-ordinary-diagnose-control")
        require(rpc("history_summary")["messages"] == 2, "ordinary control not written")
        children = h.pair(p, release)
    d.reap_descendants()
    r.reaped(*children)
    difference = set((cfg.parent/"sessions").rglob("session.json")) - old_slots
    just_created, = difference
    sibling = (work, cfg, env, just_created.parent, json.loads(just_created.read_text())["session_id"])
    require(sibling[-1] != sid, "expected two exact UUIDs")
    runtime = root/"runtime"
    state = runtime/"state"
    c_leaf = leaf_for(runtime, sibling)
    a_leaf = leaf_for(runtime, group)
    require(not c_leaf.exists() and a_leaf.is_dir(), "wrong test custody inventory")
    def check(target, expected):
        before = snapshot(cfg.parent), snapshot(state)
        status = diag(release, target, expected)
        require(before == (snapshot(cfg.parent), snapshot(state)),
                "diagnostic changed content or files in profile, donor or custody")
        return status
    check(sibling, ORDINARY)
    check(group, PUBLISHED)
    check((*group[:-1], sibling[-1]), None)
    c_leaf.mkdir(mode=0o700)
    try:
        check(sibling, None)
    finally:
        c_leaf.rmdir()
    # Move just our generated receiver, never the profile/metadata or donor.
    # Diagnosis reports its deliberately limited scope; actual reopen refuses.
    receiver, parked = a_leaf/"receiver", a_leaf/"temporary-absent-receiver"
    receiver.rename(parked)
    try:
        check(group, PUBLISHED)
        cmd, e, token = up.prior.live_http(release/"proteus", cfg, work, env, slot, sid, "inspect")
        res = s["probe"]("full reopen control with absent receiver", cmd, work, e)
        d.reap_descendants()
        require(res["exit"] == 1 and s["ready_port"](res["stdout"]) is None,
                "full reopen accepted missing receiver")
    finally:
        parked.rename(receiver)
    up.stock_probe(group, rows, release, "e2d56-fixture admitted anchored")
    require(sha(journal) == donor and not c_leaf.exists(), "legacy donor or sibling changed")
    return dict(backend=backend, ordinary=True, published_donor=True, wrong_uuid_refused=True,
                incomplete_custody_refused=True, absent_receiver_donor_status_only=True,
                absent_receiver_full_open_refused=True, diagnostic_content_unchanged=True,
                exact_history_after_restore=len(rows))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--disposable-native-diagnosis", action="store_true")
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--worker", type=Path, required=True)
    parser.add_argument("--core-tree", required=True)
    parser.add_argument("--worker-tree", required=True)
    args = parser.parse_args()
    require(args.disposable_native_diagnosis, "synthetic proof flag required")
    for tree in (args.core_tree, args.worker_tree):
        require(len(tree) == 40 and all(c in "0123456789abcdef" for c in tree),
                "expected complete pinned composite Git tree")
    core, cr = build(args.core, "proteus", args.core_tree)
    worker, wr = build(args.worker, "proteus-session-storage-module", args.worker_tree)
    sizes = cr["bytes"] + wr["bytes"]
    require(shutil.disk_usage("/tmp").free > FLOOR + (32 << 20) + sizes,
            "insufficient independent space for a disposable release")
    require(shutil.disk_usage(W).free > FLOOR + (28 << 20), "insufficient working space")
    refer = h.pinned(W, *h.REFERENCE)
    root = Path("/tmp")/("proteus-e2d56-"+secrets.token_hex(8))
    root.mkdir(mode=0o700)
    mask = os.umask(0o077)
    try:
        runtime = root/"runtime"
        release = runtime/"releases/20261207T053000Z-1"
        (release/"bin").mkdir(parents=True, mode=0o700)
        (runtime/"state/session-cutover-v1").mkdir(parents=True, mode=0o700)
        (runtime/"current").symlink_to(release.relative_to(runtime))
        for src, dest in ((core,release/"proteus"), (worker,release/"bin"/worker.name)):
            shutil.copy2(src,dest)
            require(sha(src) == sha(dest), "exact release copy changed")
        results = [run_one(root, release, name, refer) for name in ("jsonl","sqlite")]
        print(json.dumps(dict(results=results, core_sha256=cr["sha256"], modules_sha256=wr["sha256"],
                             core_tree=cr["tree"], modules_tree=wr["tree"],
                             fixture_only=True, sandbox_success=False, migration_default_changed=False),
                         sort_keys=True))
    finally:
        os.umask(mask)
        shutil.rmtree(root)

if __name__ == "__main__":
    main()
