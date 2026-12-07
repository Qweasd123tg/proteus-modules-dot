"""Verify ordinary explicit reopen after offline transfer, only in a fresh synthetic tree."""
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

STAND = Path(__file__).resolve().parent.parent
UP = STAND / "pr11e2e59-release-proof/upgrade.py"
assert hashlib.sha256(UP.read_bytes()).hexdigest() == "2cff07319ea288af241fb07ec854eebb4f7ac5e719f75d06ca382c419153ec78"
spec = importlib.util.spec_from_file_location("release_proof", UP)
up = importlib.util.module_from_spec(spec); spec.loader.exec_module(up)
h, s, d, r, sha, require = up.h, up.s, up.d, up.r, up.sha, up.require

def target_files(slot, journal):
    return [slot / "session.json", journal, slot.parent / ("." + slot.name + ".storage-control.json")]

def ordinary_probe(release, group, sibling, journal, method, label):
    work, cfg, env, slot, sid = group
    env = dict(env, PATH=f"{release}/bin:/usr/bin:/bin")
    require(not any(k.startswith("PROTEUS_") for k in env), "unexpected product option")
    before = [sha(p) for p in target_files(slot, journal)]
    catalog = up.prior.sha_catalog(cfg)
    require(catalog == {slot.name, sibling.name}, "test must have two distinguishable chats")
    core = release / "proteus"
    cmd = [core, "--config", cfg, "--cwd", work, "--resume-session", slot]
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        token = secrets.token_hex(32)
        if method == "HTTP":
            cmd += ["--expect-session-id", sid, "server", "http", "--host", "127.0.0.1",
                    "--port", "0", "--token", token, "--ready-stdout"]
        else:
            cmd += ["server", "stdio"]
        p = subprocess.Popen(cmd, env=env, cwd=work, stdin=subprocess.PIPE,
                             stdout=out, stderr=err, start_new_session=True)
        try:
            request = b'{"id":"cold-writer","type":"send","text":"must-not-appear"}\n'
            p.communicate(request if method == "stdio" else b"", timeout=10)
        finally:
            s["reap_on_error"](p)
            d.reap_descendants()
        stdout, stderr = s["capture"](out), s["capture"](err)
    attribution = "legacy session ownership was transferred to Conversation"
    if p.returncode != 1 or s["ready_port"](stdout) or attribution not in stderr:
        safe = stderr.replace(token, "<test-token>").replace(str(work.parent.parent), "<fixture>")
        raise RuntimeError(f"{label}/{method} unexplained result: exit={p.returncode}, stdout={stdout[:300]}, stderr={safe[-2100:]}")
    require(not stdout.strip(), "unexpected output before rejection")
    require(before == [sha(q) for q in target_files(slot, journal)], "stock canonical file mutated")
    require(up.prior.sha_catalog(cfg) == catalog, "slot inventory changed")
    return {"method": method, "exit": p.returncode, "attribution": attribution}

def sibling_make(group, rel, kind):
    work, cfg, env, slot, sid = group
    env = dict(env, PATH=f"{rel}/bin:/usr/bin:/bin")
    with h.session(rel/"proteus", cfg, work, env, rel, None) as (rpc, p):
        rpc("send", text=f"{kind}-sibling-seed")
        require(rpc("history_summary")["messages"] == 2, "missing sibling seed")
        workers = h.pair(p, rel)
    d.reap_descendants(); r.reaped(*workers)
    found, = [m for m in (cfg.parent/"sessions").rglob("session.json") if m.parent != slot]
    sib_id = json.loads(found.read_text())["session_id"]
    require(sib_id != sid, "sibling UUID collision")
    return found.parent, sib_id

def sibling_check(group, rel, data, expected, label):
    work, cfg, env, slot, sid = group
    sibling, sib_id = data
    env = dict(env, PATH=f"{rel}/bin:/usr/bin:/bin")
    with h.session(rel/"proteus", cfg, work, env, rel, sibling) as (rpc, p):
        require(rpc("history_summary")["messages"] == expected, "wrong sibling size")
        rpc("send", text=f"sibling-{label}")
        require(rpc("history_summary")["messages"] == expected+2, "sibling write failed")
        workers = h.pair(p, rel)
    d.reap_descendants(); r.reaped(*workers)
    with h.session(rel/"proteus", cfg, work, env, rel, sibling) as (rpc,p):
        require(rpc("history_summary")["messages"] == expected+2, "sibling cold write lost")
        workers = h.pair(p, rel)
    d.reap_descendants(); r.reaped(*workers)
    require(json.loads((sibling/"session.json").read_text())["session_id"] == sib_id, "sibling UUID changed")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--disposable-after-publish", action="store_true")
    require(ap.parse_args().disposable_after_publish, "requires synthetic scope")
    require(shutil.disk_usage(STAND).free > (2048+32)<<20, "insufficient working disk space")
    refer = h.pinned(STAND, *h.REFERENCE)
    root = Path("/tmp") / ("proteus-e2d56-"+secrets.token_hex(8))
    root.mkdir(mode=0o700)
    old = os.umask(0o077)
    try:
        runtime = root/"runtime"
        custody = runtime/"state/session-cutover-v1"
        custody.mkdir(parents=True, mode=0o700)
        b = up.release(runtime,"20261207T044000Z-2",up.B)
        cases = {}
        for kind in ("jsonl", "sqlite"):
            group, (journal, donor), rows = up.seed(root,b,kind,refer)
            cases[kind] = group, journal, donor, rows, sibling_make(group,b,kind)
        leaves = sorted(p.name for p in custody.iterdir())
        require(len(leaves)==2, "expected two independently published synthetic slots")
        results = []
        for j,label in enumerate(("E2d58","E2d57")):
            if j:
                shutil.rmtree(b)
                b = up.release(runtime,"20261207T043000Z-1",up.A)
            for kind, (group,journal,donor,rows,sib) in cases.items():
                probes = [ordinary_probe(b,group,sib[0],journal,method,label)
                          for method in ("HTTP","stdio")]
                sibling_check(group,b,sib,2+j*2,label)
                recovered = up.stock_probe(group,rows,b,"e2d56-fixture admitted anchored")
                require(recovered==rows and sha(journal)==donor, "selected history changed")
                results.append({"release":label,"backend":kind,"probes":probes,
                                "exact_migrated_rows":len(rows),"sibling_after_cold_reopen":4+j*2})
        require(sorted(p.name for p in custody.iterdir())==leaves, "second custody leaf appeared")
        print(json.dumps({"results":results,"ordinary_env_fixture_unset":True,
                          "selected_seed_and_verify_fixture_only":True,"oldest_tested":"E2d57",
                          "canonical_donor_control_metadata_unchanged_during_refusal":True},sort_keys=True))
    finally:
        os.umask(old)
        shutil.rmtree(root)
if __name__=="__main__": main()
