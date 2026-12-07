"""Exercise a freshly installed neutral Core over loopback, only on disposable histories."""
import argparse
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sqlite3
import contextlib
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "pr11e2e74-build"
CORE_ARCHIVE = Path("/tmp/proteus-e2d74-mixed-archive/core.elf.zst")
WORKER = ROOT / "pr11e2e66-build"
FEATURES={"private-conversation","private-installed-diagnosis","private-installed-worker-pin","private-neutral-workspace","private-pinned-installed-reader"}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def hashed_module(name, path, pin):
    with path.open("rb") as source:
        require(hashlib.file_digest(source, "sha256").hexdigest() == pin, f"changed {name}")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot(e67, e65, e63, up, lane):
    e67.check_stock(e65, up, lane)
    require(e67.durable(e63, up, lane, 2) == lane["snapshot"], "changed receiver commit")
    cfgdir = lane["group"][1].parent
    pref = [*(cfgdir / "model-selections").glob("*.json"),
            *(cfgdir / "sessions").rglob("model-selection.json")]
    # The whole saved inventory, not merely the two successful GET responses.
    return (frozenset((str(p.relative_to(cfgdir)), up.sha(p)) for p in pref),
            frozenset(str(p.relative_to(cfgdir)) for p in (cfgdir / "sessions").rglob("session.json")))


def one(e67, e65, e63, up, oracle, release, lane, ordinary_first):
    work,cfg,env,slot,sid=lane["group"]
    ordinary,nid,_=lane["neighbor"]
    before=snapshot(e67,e65,e63,up,lane)
    def journal_rows():
        if lane["backend"]=="jsonl":
            return tuple((ordinary/"journal.jsonl").read_bytes().splitlines(keepends=True))
        dbpath=ordinary/"journal.sqlite"
        with contextlib.closing(sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            db.execute("PRAGMA query_only=ON")
            return tuple(db.execute("SELECT sequence, record_id, payload FROM journal ORDER BY sequence"))
    base_rows=journal_rows()
    token=secrets.token_hex(32)
    argv=[str(release/"proteus"),"--config",str(cfg),"--cwd",str(work),
          "--workspace-only","--workspace-confirmed-reads","server","http",
          "--host","127.0.0.1","--port","0","--token",token,"--ready-stdout"]
    clean={k:v for k,v in env.items() if not k.startswith("PROTEUS_")}
    clean["PATH"]=f"{release}/bin:/usr/bin:/bin"
    with tempfile.TemporaryFile(dir=work) as out,tempfile.TemporaryFile(dir=work) as err:
        proc=subprocess.Popen(argv,cwd=work,env=clean,stdin=subprocess.DEVNULL,
                              stdout=out,stderr=err,start_new_session=True)
        workers=set()
        try:
            until=time.monotonic()+18
            while (port:=up.s["ready_port"](up.s["capture"](out))) is None:
                require(proc.poll() is None and time.monotonic()<until,
                        "paired mixed owner not ready: "+up.s["capture"](err)[-1000:].replace(token,"<redacted>"))
                time.sleep(.02)
            def request(route,data=None,*,status=200):
                require(proc.poll() is None,"one ownership listener died unexpectedly")
                return e65.request(port,token,route,data,status=status)
            def resume(path,id_,tag):
                response=request("/resume",dict(id=tag,session_dir=str(path),expected_session_id=id_))
                require(response.get("id")==tag,"uncorrelated response")
                return response
            require(request("/bootstrap")=={"session_dir":None,"cwd":str(work)},
                    "mixed listener chose an initial session")
            require(oracle.identities(request("/sessions"))=={(str(ordinary),nid)},
                    "experiment changed default stock catalog")
            require(resume(slot,nid,"wrong-uuid").get("ok") is False
                    and resume(ordinary,sid,"wrong-ordinary-uuid").get("ok") is False,
                    "wrong identity bound a slot")
            pair=((ordinary,nid),(slot,sid)) if ordinary_first else ((slot,sid),(ordinary,nid))
            for path,who in pair:
                reply=resume(path,who,"exact-bind")
                require(reply.get("ok") is True and reply.get("output",{}).get("session_dir")==str(path)
                        and reply.get("output",{}).get("workspace_path")==str(work),
                        "exact attach refused or selected the wrong workspace: "+str(reply.get("error",""))[-700:])
            selected=e65.read_history(port,token,slot,sid)
            require(selected==lane["visible"] and len(selected)==6,"mixed reader lost selected history")
            stock=e65.read_history(port,token,ordinary,nid)
            require(len(stock) in (2,4),"ordinary sibling not independently available")
            send=request("/send",dict(id="deny-selected-write",text="disposable selected write must fail",
                                      session_dir=str(slot)))
            require(send.get("ok") is False,"migrated read-only attachment accepted write")
            require(resume(slot,nid,"wrong-again").get("ok") is False
                    and e65.read_history(port,token,slot,sid)==selected
                    and e65.read_history(port,token,ordinary,nid)==stock,
                    "read-only refusal changed an attached view")
            e67.check_stock(e65,up,lane)
            require(snapshot(e67,e65,e63,up,lane)==before,"one durable history changed during read smoke")
            text=f"synthetic-{lane['backend']}-ordinary-{int(ordinary_first)}"
            sent=request("/send",dict(id="ordinary-canary",text=text,session_dir=str(ordinary)))
            require(sent.get("ok") is True and sent.get("id")=="ordinary-canary",
                    "ordinary canary did not use existing dispatch: "+str(sent.get("error",""))[-650:])
            after=e65.read_history(port,token,ordinary,nid)
            up.prior.canned_append(stock,after,text)
            require(e65.read_history(port,token,slot,sid)==selected,
                    "ordinary canary changed selected snapshot")
            rows=journal_rows()
            require(len(rows)>len(base_rows) and rows[:len(base_rows)]==base_rows,
                    "native ordinary canary did not append to independent stock journal")
            # Treat only the explicitly authorized stock canary as new baseline.
            lane["neighbor"]=(ordinary,nid,e67.snapshot_neighbor(up,ordinary,lane["backend"]))
            require(snapshot(e67,e65,e63,up,lane)==before,
                    "ordinary turn modified selected durable proof or storage inventory")
            workers=up.h.pair(proc,release)
            ack=False
            try:
                ack=request("/shutdown",{}).get("ok") is True
            except (http.client.RemoteDisconnected,ConnectionResetError):
                pass
            require(proc.wait(timeout=15)==0,"mixed owner did not exit normally")
            up.d.reap_descendants()
            up.r.reaped(proc.pid,*workers)
            # A valid SQLite writer may checkpoint the WAL on exit. The exact
            # logical rows and metadata must stay fixed across that checkpoint.
            require(journal_rows()==rows,"ordinary journal rows changed at shutdown")
            observed=e67.snapshot_neighbor(up,ordinary,lane["backend"])
            old_observed=lane["neighbor"][2]
            journal=ordinary/("journal.sqlite" if lane["backend"]=="sqlite" else "journal.jsonl")
            require({p:v for p,v in observed.items() if p!=journal}==
                    {p:v for p,v in old_observed.items() if p!=journal},
                    "ordinary metadata or Control changed at shutdown")
            lane["neighbor"]=(ordinary,nid,observed)
            require(snapshot(e67,e65,e63,up,lane)==before,"shutdown changed selected persisted state")
            return {"single_listener":True,"stock_ordinary_exact":True,"selected_history_exact":True,
                    "selected_messages":len(selected),"ordinary_messages":len(stock),
                    "wrong_uuid_refused":True,"selected_send_refused":True,
                    "ordinary_canary_appended":True,"ordinary_after":len(after),
                    "selected_independent_state_unchanged":True,"shutdown_ack":ack,
                    "exit_zero_without_signal":True,"order":"ordinary-first" if ordinary_first else "selected-first"}
        finally:
            if proc.poll() is None:
                up.s["reap_on_error"](proc)
                up.d.reap_descendants()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-inputs", action="store_true")
    mode.add_argument("--disposable-native-neutral", action="store_true")
    parser.add_argument("--core-receipt", type=Path, default=BUILD / "core.json")
    parser.add_argument("--core-archive", type=Path, default=CORE_ARCHIVE)
    parser.add_argument("--core-tree", help="full expected tree (default: exact build target-tree)")
    a = parser.parse_args()
    e67 = hashed_module("e67", ROOT / "pr11e2e67-acceptance/continue-confirmed.py",
                        "bbfb76face01bbae6380116e4ffa13565bc10c60cbc16682b510da2aafcd9f24")
    oracle = hashed_module("e69neutral", ROOT / "pr11e2e70-run/oracle.py",
                           "5bb9cf823cb2aabe0959a589b0e84f49e25778864274d0c0f6538a5cb61bd29f")
    e66, e65, e63, up = e67.load()
    core = e66.read_receipt(a.core_receipt, a.core_tree or (BUILD / "target-tree").read_text().strip(),
                            "proteus", FEATURES)
    wr = WORKER / "modules.json"
    wa = WORKER / "modules.elf.zst"
    require(e66.sha(wr) == "2e1c5854a3771c0ca9d9147f93f27a3675908c4f3afed03598293ae504dfd79b" and
            e66.sha(wa) == "49a7cd8a2ed4bf13610a7307ea174359e26268da3d0144f7c516f78fbad0de10",
            "nonfixture worker receipt/archive changed")
    worker = e66.read_receipt(wr, "d4208992d4efcbee7f935faac3b03af29bff5df8", e63.WORKER,
                              e66.WORKER_FEATURES)
    require(a.core_archive.is_file(), "candidate archive missing")
    seed, archives = [], []
    for label, binary, tree, expected in e66.SEED_BUILDS:
        receipt = e66.SEED / (label + ".json")
        require(e66.sha(receipt) == expected, "seed receipt changed")
        seed.append(e63.build(up, receipt, binary, tree))
        archives.append(e66.SEED / (label + ".elf.zst"))
    reference = up.h.pinned(ROOT, *up.h.REFERENCE)
    if a.check_inputs:
        print(json.dumps(dict(core_receipt_sha=core["sha256"], worker_receipt_sha=worker["sha256"],
                              core_archive_verified_on_install_only=True)))
        return
    require(os.path.samefile("/proc/self/fd/9", ROOT / "native.lock"), "missing shared stand lock")
    def floor(extra=0):
        require(shutil.disk_usage(ROOT).free > e63.FLOOR and
                shutil.disk_usage("/tmp").free > e63.FLOOR + extra, "disk floor exceeded")
    floor((32 << 20) + max(sum(x["bytes"] for x in seed), core["bytes"] + worker["bytes"]))
    old_mask = os.umask(0o077)
    results = []
    try:
        up.d.own_descendants()
        with e66.isolated_root() as root:
            home = root / "runtime"
            (home / "state/session-cutover-v1").mkdir(parents=True)
            old = e66.install_pair(e63, up, home, "20261207T100000Z-1", seed, archives)
            lanes = []
            for backend in ("jsonl", "sqlite"):
                lane = e65.prepare_history(e63, up, root, old, backend, reference)
                lane["publication"] = lane["leaf"] / "custody/prepared-selection-v1.json"
                lane["publication_sha"] = e66.sha(lane["publication"])
                e67.prepare_neighbor(e66, up, old, lane)
                lanes.append(lane)
            custody = {l["leaf"].name for l in lanes}
            require(len(custody) == 2, "two independently owned transfers required")
            up.d.reap_descendants()
            shutil.rmtree(old)  # disposable seeding release, never an installed user release
            floor((16 << 20) + core["bytes"] + worker["bytes"])
            release = e66.install_pair(e63, up, home, "20261207T100100Z-2", [core, worker],
                                       [a.core_archive, wa])
            for lane in lanes:
                lane["custody_entries"] = custody
                for order in (True, False):
                    receipt = one(e67, e65, e63, up, oracle, release, lane, order)
                    receipt["backend"] = lane["backend"]
                    results.append(receipt)
                    print(json.dumps(receipt, sort_keys=True), flush=True)
            require(len(results)==4,"missing one order/backend")
    finally:
        os.umask(old_mask)
    print(json.dumps(dict(finished=4, ordinary_and_selected_read=True, desktop_tested=False,
                          core=core["sha256"], worker=worker["sha256"], outcomes=results),
                     sort_keys=True))


if __name__ == "__main__":
    main()
