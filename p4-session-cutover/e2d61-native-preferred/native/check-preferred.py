"""Native preferred-session regression against exact patched Core; disposable fixtures only."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlencode

STAND = Path(__file__).resolve().parent.parent
OLD_DRIVER = STAND / "pr11e2e60-native/ordinary-reopen.py"
assert hashlib.sha256(OLD_DRIVER.read_bytes()).hexdigest() == "51adce37b6737cbda4599ccac6a5df40670833b5579fa7b747094886e6a64e9b"
spec = importlib.util.spec_from_file_location("ordinary", OLD_DRIVER)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
up, h, s, d, r, sha, require = old.up, old.h, old.s, old.d, old.r, old.sha, old.require

CORE_TREE = "5712810930f374b1beb4d04adb24b6205a5b62db"
RECEIPT = STAND / "pr11e2e61-build/core.json"
TRANSFERRED = "legacy session ownership was transferred to Conversation"
MISSING = "session no longer exists"
PREFERRED_WARNING = "warning: could not restore preferred HTTP session"
FLOOR = 2 << 30

def read_core():
    obj = json.loads(RECEIPT.read_text())
    path = Path(obj["path"])
    require(path.is_absolute() and path.resolve(strict=True) == path and path.is_file()
            and os.access(path, os.X_OK), "invalid exact compiled Core path")
    require(obj["tree"] == CORE_TREE and obj["profile"]["test"] is False
            and set(obj["features"]) == {"private-conversation", "private-installed-e2d56"},
            "wrong exact compiled Core identity")
    with path.open("rb") as f:
        require(f.read(4) == b"\x7fELF", "receipt does not name a Linux executable")
    require(path.stat().st_size == obj["bytes"] and sha(path) == obj["sha256"],
            "Core artifact differs from build receipt")
    return path, obj["sha256"]

def make_neighbor(group, release, label):
    work, cfg, env, slot, sid = group
    env = dict(env, PATH=f"{release}/bin:/usr/bin:/bin")
    before = set((cfg.parent / "sessions").rglob("session.json"))
    with h.session(release/"proteus", cfg, work, env, release, None) as (rpc, p):
        require(rpc("history_summary")["messages"] == 0, "expected fresh stock history")
        rpc("send", text=label)
        require(rpc("history_summary")["messages"] == 2, "ordinary seed missing")
        workers = h.pair(p, release)
    d.reap_descendants(); r.reaped(*workers)
    meta, = set((cfg.parent / "sessions").rglob("session.json")) - before
    return meta.parent, json.loads(meta.read_text())["session_id"]

def canonical_files(group, neighbors, journal):
    cfg, slot = group[1], group[3]
    paths = old.target_files(slot, journal) + [cfg]
    for dirname, _ in neighbors:
        paths += old.target_files(dirname, dirname / journal.name)
    return {str(p): sha(p) for p in paths}

def actual_images(proc, core, worker):
    require((Path("/proc") / str(proc.pid) / "exe").resolve(strict=True) == core,
            "receiver did not start the expected Core")
    pids = []
    for proc_path in Path("/proc").iterdir():
        if not proc_path.name.isdecimal() or proc_path.name == str(proc.pid):
            continue
        try:
            pid = int(proc_path.name)
            if os.getsid(pid) == proc.pid and (proc_path/"exe").resolve(strict=True) == worker:
                pids.append(pid)
        except (ProcessLookupError, FileNotFoundError, PermissionError):
            continue
    require(pids, "ready server did not run the expected storage executable")
    return pids

def preferred(core, worker, group, requested, expected, failure=None, missing=False):
    work, cfg, env, _, _ = group
    env = dict(env, PATH=f"{worker.parent}:/usr/bin:/bin",
               PROTEUS_HTTP_PREFERRED_SESSION=str(requested))
    require([k for k in env if k.startswith("PROTEUS_")] == ["PROTEUS_HTTP_PREFERRED_SESSION"],
            "unexpected fixture-specific environment in the ordinary HTTP path")
    if missing:
        require(not requested.exists() and not requested.is_symlink(), "missing control is not missing")
    token = secrets.token_hex(32)
    cmd = [core, "--config", cfg, "--cwd", work, "server", "http", "--host", "127.0.0.1",
           "--port", "0", "--token", token, "--ready-stdout"]
    pids = []
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        process = subprocess.Popen(cmd, env=env, cwd=work, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=err, start_new_session=True)
        try:
            if failure:
                require(process.wait(timeout=12) == 1, "transferred target did not exit with code 1")
                stderr = s["capture"](err).replace(token, "<test token>")
                stdout = s["capture"](out)
                require(not stdout.strip() and failure in stderr and PREFERRED_WARNING not in stderr,
                        "unexpected error or HTTP readiness: " + stderr[-520:].replace(str(work.parent.parent), "<fixture>"))
                return {"exit": 1, "ready": False, "exact_error": failure, "turns_sent": 0}
            end = time.monotonic()+12
            while (port := s["ready_port"](s["capture"](out))) is None:
                if process.poll() is not None or time.monotonic() > end:
                    diag = s["capture"](err).replace(token, "<test token>")
                    raise RuntimeError("ordinary preferred startup not ready: " + diag[-650:].replace(str(work.parent.parent), "<fixture>"))
                time.sleep(.025)
            pids = actual_images(process, core, worker)
            expected_path, expected_id, expected_seed = expected
            boot = s["request"](port, token, "/bootstrap")
            require(boot["cwd"] == str(work) and boot["session_dir"] == str(expected_path),
                    "server opened a different workspace or saved slot")
            view = s["request"](port, token, "/conversation?" + urlencode({"session_dir": boot["session_dir"]}))
            rows = view["conversation"]["messages"]
            require(view["source"]["session_id"] == expected_id and len(rows) == 2
                    and expected_seed in json.dumps(rows), "opened history or UUID differs")
            stderr = s["capture"](err)
            require((PREFERRED_WARNING in stderr) == missing and ((MISSING in stderr) == missing)
                    and TRANSFERRED not in stderr, "ambiguous diagnostic")
            response = s["request"](port, token, "/shutdown", {"id": "e2d61-check"})
            require(response.get("ok") and process.wait(timeout=8) == 0, "unclean ordinary shutdown")
            return {"exit": 0, "ready": True, "exact_uuid_and_seed": True, "rows": len(rows),
                    "expected_missing_warning": missing, "turns_sent": 0}
        finally:
            s["reap_on_error"](process)
            d.reap_descendants()
            if pids:
                r.reaped(*pids)

def one(root, release, core, worker, kind, ref):
    group, (journal, donor_hash), select_rows = up.seed(root, release, kind, ref)
    cfg, target, sid = group[1], group[3], group[4]
    work = group[0]
    first_tag, latest_tag = f"{kind}-earlier-stock", f"{kind}-latest-stock"
    earlier = make_neighbor(group, release, first_tag)
    time.sleep(0.15)
    latest = make_neighbor(group, release, latest_tag)
    require(len({earlier[1], latest[1], sid}) == 3, "ambiguous fixture identities")
    # An exact, well-shaped missing directory in this workspace, not a bad
    # alias, an external path, a config change, or a malformed request.
    missing = next(target.parent / f"{i:010d}" for i in range(10)
                   if not (target.parent / f"{i:010d}").exists())
    require(missing.parent == earlier[0].parent == latest[0].parent == target.parent,
            "test slots must share one workspace")
    recorded = up.prior.sha_catalog(cfg)
    require(recorded == {target.name, earlier[0].name, latest[0].name}, "wrong initial catalog")
    custody = root / "runtime/state/session-cutover-v1"
    custody_leaves = {p.name for p in custody.iterdir()}
    require(custody_leaves, "missing established custody")
    before = canonical_files(group, (earlier, latest), journal)
    refused = preferred(core, worker, group, target, None, failure=TRANSFERRED)
    fallback = preferred(core, worker, group, missing, (*latest, latest_tag), missing=True)
    valid = preferred(core, worker, group, earlier[0], (*earlier, first_tag))
    require(canonical_files(group, (earlier, latest), journal) == before,
            "ordinary read/startup changed a canonical file")
    require(up.prior.sha_catalog(cfg) == recorded and not missing.exists()
            and {p.name for p in custody.iterdir()} == custody_leaves,
            "catalog or selected custody inventory changed")
    require(up.stock_probe(group, select_rows, release, "e2d56-fixture admitted anchored") == select_rows
            and sha(journal) == donor_hash, "selected state changed")
    return {"backend": kind, "migrated_refused": refused, "missing_fallback_to_latest": fallback,
            "valid_nonlatest_opened": valid, "all_canonical_hashes_unchanged": True,
            "canonical_files_hashed": len(before), "selected_four_rows_preserved": True,
            "stock_catalog_and_custody_inventory_unchanged": True}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--disposable-patched-core", action="store_true")
    require(ap.parse_args().disposable_patched_core, "requires deliberate isolated run")
    patched, digest = read_core()
    require(shutil.disk_usage(STAND).free > FLOOR, "working disk under 2 GiB floor")
    require(shutil.disk_usage("/tmp").free > FLOOR + (174 << 20), "/tmp lacks 2 GiB + 174 MiB")
    ref = h.pinned(STAND, *h.REFERENCE)
    root = Path("/tmp") / ("proteus-e2d56-" + secrets.token_hex(8))
    root.mkdir(mode=0o700)
    prev = os.umask(0o077)
    try:
        runtime = root / "runtime"
        (runtime / "state/session-cutover-v1").mkdir(parents=True, mode=0o700)
        release = up.release(runtime, "20261207T044000Z-2", up.B)
        worker = release / "bin/proteus-session-storage-module"
        results = [one(root, release, patched, worker, kind, ref) for kind in ("jsonl", "sqlite")]
        require(sha(patched) == digest and sha(worker) == up.pinned[up.B][1],
                "sealed executable changed during the probe")
        require(shutil.disk_usage("/tmp").free > FLOOR and shutil.disk_usage(STAND).free > FLOOR,
                "free-space safety floor")
        print(json.dumps({"core_sha256": digest, "core_tree": CORE_TREE,
                          "worker_sha256": up.pinned[up.B][1], "seed_core_sha256": up.pinned[up.B][0],
                          "ordinary_patched_http": True, "transfer_and_post_read_fixture_only": True,
                          "desktop_packaging_or_sandbox_claim": False, "results": results}, sort_keys=True))
    finally:
        os.umask(prev)
        shutil.rmtree(root)

if __name__ == "__main__":
    main()
