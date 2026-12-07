"""Native, nonshipping A->B cold-reopen witness; only disposable synthetic chats."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
from urllib.parse import urlencode

W = Path(__file__).resolve().parent.parent
A = W / "pr11e2fa-stand"
B = W / "pr11e2fb-stand"
CONTROL_SHA = "c0a7e562d961fc5d7822c7fdbecfa5e4217566b68c598055b02305c135c2cced"
driver = B / "accept-dynamic.py"
with driver.open("rb") as file:
    assert hashlib.file_digest(file, "sha256").hexdigest() == CONTROL_SHA
spec = importlib.util.spec_from_file_location("prior_proof", driver)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
h, s, d, r, sha, require = prior.h, prior.s, prior.d, prior.r, prior.sha, prior.require
pinned = {
    A: ("ef55d1872d934bc98b7c93a7ee0e7550d0e9ba74000276cebd8647d4735bed2a",
        "8083a54e1325143a8ad75af924138385b815d011254949f0b7f8c4389055a526"),
    B: ("f8c73546e7bd5803c88ceea743fb060b95d8f0c4dba94ecf691445fba110d1e3",
        "cd1684e9b05440699d0655b5e1c9b3837c0788bd6fd70b07cd4820844055ec1d"),
}

def release(runtime, name, archive):
    loc = runtime / "releases" / name
    (loc / "bin").mkdir(parents=True, mode=0o700)
    for dest, digest in zip((loc / "proteus", loc / "bin/proteus-session-storage-module"), pinned[archive], strict=True):
        src = archive / "exact-native" / dest.name
        require(sha(src) == digest, "exact archived pair changed")
        require(shutil.disk_usage("/tmp").free > (2064 << 20) + src.stat().st_size,
                "insufficient temporary disk space")
        shutil.copy2(src, dest)
        require(sha(dest) == digest, "copied executable changed")
    staging = runtime / "next"
    staging.symlink_to(loc.relative_to(runtime))
    staging.replace(runtime / "current")
    require((runtime / "current").resolve(strict=True) == loc, "wrong current release")
    return loc

def stock_probe(group, origin, release_path, phase, txt=None):
    workspace, cfg, env, slot, sid = group
    core = release_path / "proteus"
    env = dict(env, PATH=f"{release_path}/bin:/usr/bin:/bin")
    with prior.accept_http(core, cfg, workspace, env, slot, sid, release_path, phase) as (
        port, token, process, workers
    ):
        query = "/conversation?" + urlencode({"session_dir": str(slot)})
        data = s["request"](port, token, query)
        require(data["source"]["session_id"] == sid, "cold UUID does not match")
        before = data["conversation"]["messages"]
        if origin is not None:
            require(before == origin, "cold history was duplicated/changed")
        if txt is not None:
            res = s["request"](port, token, "/send", {
                "id": txt, "text": txt, "session_dir": str(slot),
            })
            require(res.get("ok") is True, "selected send failed")
            rows = s["request"](port, token, query)["conversation"]["messages"]
            prior.canned_append(before, rows, txt)
        else:
            rows = before
        require(h.pair(process, release_path) == workers, "release or processes changed")
    return rows

def seed(root, a, backend, refer):
    place = root / backend
    place.mkdir(mode=0o700)
    workspace = s["directory"](place / "workspace")
    cfg = s["directory"](place / "config") / "profile.json"
    env = s["bare_env"](place)
    old_env = dict(env, PATH=f"{a}/bin:/usr/bin:/bin")
    s["write_profile"](cfg, workspace, "proteus-session-storage-module", refer, backend)
    conf = json.loads(cfg.read_text())
    for key, value in list(conf["components"].items()):
        if value["command"] == "proteus-session-storage-module":
            del conf["components"][key]
    conf["components"]["e2d56-storage"] = {
        "command": "proteus-session-storage-module",
        "env_allowlist": ["PATH"],
        "exports": {"session_storage": {"jsonl": {}, "sqlite": {}}},
    }
    conf["modules"].update(workflow="coding.single_loop", context="simple", policy="allow_all")
    conf["agent_control"] = {"surface": "none"}
    conf["components"]["e2d36-local-reference"]["exports"].update(
        workflow={"coding.single_loop": {}}, context={"simple": {}}, policy={"allow_all": {}}
    )
    cfg.write_text(json.dumps(conf))
    core = a / "proteus"
    with h.session(core, cfg, workspace, old_env, a, None) as (rpc, p):
        rpc("send", text=f"{backend}-seed")
        require(rpc("history_summary")["messages"] == 2, "seed lost")
        workers = h.pair(p, a)
    d.reap_descendants()
    r.reaped(*workers)
    meta, = list((cfg.parent / "sessions").rglob("session.json"))
    slot, sid = meta.parent, json.loads(meta.read_text())["session_id"]
    cmd, e, token = prior.live_http(core, cfg, workspace, old_env, slot, sid, "publish")
    res = s["probe"]("release A synthetic transfer", cmd, workspace, e)
    require(res["exit"] == 0 and "e2d56-fixture published genesis" in res["stderr"],
            res["stderr"][-1000:].replace(token, "<test token>"))
    d.reap_descendants()
    source = slot / ("journal.sqlite" if backend == "sqlite" else "journal.jsonl")
    first = stock_probe((workspace, cfg, env, slot, sid), None, a, "e2d56-fixture admitted genesis", f"{backend}-A")
    require(len(first) == 4, "unexpected A transcript size")
    return (workspace, cfg, env, slot, sid), (source, sha(source)), first

def main():
    args = argparse.ArgumentParser()
    args.add_argument("--disposable-native-releases", action="store_true")
    require(args.parse_args().disposable_native_releases, "requires explicit synthetic scope")
    refer = h.pinned(W, *h.REFERENCE)
    root = Path("/tmp") / ("proteus-e2d56-" + secrets.token_hex(8))
    root.mkdir(mode=0o700)
    try:
        os.umask(0o077)
        runtime = root / "runtime"
        state = runtime / "state/session-cutover-v1"
        state.mkdir(parents=True, mode=0o700)
        a = release(runtime, "20261207T043000Z-1", A)
        previous = {kind: seed(root, a, kind, refer) for kind in ("jsonl", "sqlite")}
        inventory = sorted(p.name for p in state.iterdir())
        require(len(inventory) == 2, "expected one unchanged custody scope per donor")
        # All A processes are closed, so reclaim only our two synthetic
        # copies before creating B. Original archived pair is preserved.
        d.reap_descendants()
        shutil.rmtree(a)
        b = release(runtime, "20261207T044000Z-2", B)
        counts = {}
        for kind, (group, (donor, old), old_rows) in previous.items():
            new_rows = stock_probe(group, old_rows, b, "e2d56-fixture admitted anchored", f"{kind}-B")
            stock_probe(group, new_rows, b, "e2d56-fixture admitted progress")
            require(sha(donor) == old and len(new_rows) == 6, "old journal or sequence changed")
            counts[kind] = [2, len(old_rows), len(new_rows), len(new_rows)]
        require(sorted(p.name for p in state.iterdir()) == inventory, "second transfer leaf appeared")
        print(json.dumps({"rows": counts, "A": pinned[A], "B": pinned[B],
                          "same_uuid": True, "donor_unchanged": True, "same_custody_leaves": True,
                          "old_processes_exited": True, "fixture_only": True,
                          "ordinary_enablement": False, "sandbox_verified": False}, sort_keys=True))
    finally:
        shutil.rmtree(root)

if __name__ == "__main__":
    main()
