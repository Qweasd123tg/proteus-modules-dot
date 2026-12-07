"""Exercise a freshly installed neutral Core over loopback, only on disposable histories."""
import argparse
import hashlib
import http.client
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

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "pr11e2e70-build"
CORE_ARCHIVE = Path("/tmp/proteus-e2d70-neutral-archive/core.elf.zst")
WORKER = ROOT / "pr11e2e66-build"
FEATURES = {"private-conversation", "private-neutral-workspace"}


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


def one(e67, e65, e63, up, oracle, release, lane, ordinary_first, *, stock_baseline=False):
    work, cfg, env, slot, sid = lane["group"]
    nslot, nid, _ = lane["neighbor"]
    ordinary, transferred = oracle.Target(str(nslot), nid), oracle.Target(str(slot), sid)
    order = (ordinary, transferred) if ordinary_first else (transferred, ordinary)
    before = snapshot(e67, e65, e63, up, lane)
    token = secrets.token_hex(32)
    args = [str(release / "proteus"), "--config", str(cfg), "--cwd", str(work),
            "--workspace-only", "server", "http", "--host", "127.0.0.1",
            "--port", "0", "--token", token, "--ready-stdout"]
    if stock_baseline:
        pos = args.index("--workspace-only")
        args[pos:pos+1] = ["--resume-session", str(nslot), "--expect-session-id", nid]
    clean = {k: v for k, v in env.items() if not k.startswith("PROTEUS_")}
    clean["PATH"] = f"{release}/bin:/usr/bin:/bin"
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        proc = subprocess.Popen(args, cwd=work, env=clean, stdin=subprocess.DEVNULL, stdout=out,
                                stderr=err, start_new_session=True)
        workers = set()
        try:
            expires = time.monotonic() + 20
            while (port := up.s["ready_port"](up.s["capture"](out))) is None:
                if proc.poll() is not None or time.monotonic() >= expires:
                    raise RuntimeError("neutral owner not ready: " +
                                       up.s["capture"](err)[-1600:].replace(token, "<token>"))
                time.sleep(.02)
            def live_config(path):
                return "/config/local?" + urlencode({"session_dir": str(path)})
            def inactive(path):
                denial = e65.request(port, token, live_config(path), status=400)
                require("session is not active; resume it first" in str(denial.get("error", "")),
                        "registry probe did not refuse an inactive saved session")
            def request(route, data=None, *, authenticated=True, status=200):
                require(proc.poll() is None and Path("/proc", str(proc.pid), "exe").resolve() ==
                        release / "proteus", "neutral listener no longer owns the paired Core")
                response = e65.request(port, token if authenticated else None, route, data, status=status)
                if route == "/sessions" and authenticated:
                    seen = oracle.identities(response)
                    print(json.dumps({"catalog": {"count": len(seen),
                        "ordinary_exact": (ordinary.path, ordinary.uuid) in seen,
                        "transferred_exact": (transferred.path, transferred.uuid) in seen,
                        "only_known": seen <= {(ordinary.path, ordinary.uuid),
                                              (transferred.path, transferred.uuid)}}}), flush=True)
                if route == "/resume" and authenticated:
                    if "expected_session_id" in data:
                        payload=dict(data, workspace=str(work), http_success=status==200, body=response)
                        verdict=subprocess.check_output([os.environ["E72_ACK_PROBE"]],
                            input=json.dumps(payload),text=True,timeout=4)
                        probe=json.loads(verdict)
                        require(probe.get("accepted") is response.get("ok")
                                and probe.get("request")==data,
                                "real Core response or request differs from checked Desktop wire")
                        print(json.dumps({"exact_client_decoder_match":True,
                             "server_accepted":response.get("ok")}),flush=True)
                    require(response.get("type") == "response" and response.get("id") == data["id"],
                            "resume response was not correlated to this request")
                    if data["id"] in {"stale-identity", "unstamped", "nil"} and not response.get("ok"):
                        inactive(nslot)
                    if data.get("expected_session_id") == sid and not response.get("ok"):
                        inactive(slot)
                return response

            if stock_baseline:
                require(request("/bootstrap") == {"session_dir": str(nslot), "cwd": str(work)},
                        "ordinary baseline did not select exact initial stock chat")
                require(oracle.identities(request("/sessions")) == {(str(nslot), nid)},
                        "ordinary stock catalog differs from the neutral stock projection")
                require(len(e65.read_history(port, token, nslot, nid)) == 2,
                        "ordinary baseline sees different stock history")
                workers = up.h.pair(proc, release)
                output = request("/request", dict(type="shutdown", id="baseline-stop"))
                require(output.get("ok") is True and output.get("id") == "baseline-stop",
                        "ordinary baseline shutdown was not confirmed")
                require(proc.wait(timeout=15) == 0, "ordinary baseline owner exit failed")
                up.d.reap_descendants()
                up.r.reaped(proc.pid, *workers)
                require(snapshot(e67, e65, e63, up, lane) == before, "ordinary baseline changed stores")
                return {"backend": lane["backend"], "normal_stock_catalog_matches_neutral": True}

            # Unauthorized shutdown must not stop even an empty workspace.
            inactive(nslot)
            inactive(slot)
            shutdown = dict(type="shutdown", id="stop-this-neutral-owner")
            request("/request", shutdown, authenticated=False, status=401)
            owned = lambda: snapshot(e67, e65, e63, up, lane)
            require(owned() == before, "startup or unauthenticated shutdown changed saved state")
            nil = request("/resume", dict(id="nil", session_dir=str(nslot),
                                          expected_session_id="00000000-0000-0000-0000-000000000000"))
            require(nil.get("ok") is False and "nil" in str(nil.get("error", "")).lower(),
                    "nil identity not rejected by its explicit guard")
            result = oracle.probe(request, owned, str(work), ordinary, transferred, order, ordinary_only=True)
            require(isinstance(request(live_config(nslot)), dict), "ordinary registry entry missing")
            inactive(slot)
            msgs = e65.read_history(port, token, nslot, nid)
            require(len(msgs) == 2, "ordinary neighbor transcript changed")
            body = "".join(p.get("payload", {}).get("Text", {}).get("text", "")
                           for p in msgs[0]["parts"])
            require(msgs[0]["role"] == "User" and body == f"{lane['backend']}-ordinary-neighbor"
                    and msgs[1]["role"] == "Assistant", "wrong ordinary neighbor content")
            workers = up.h.pair(proc, release)
            require(owned() == before, "restore changed saved state")
            ack = False
            try:
                reply = request("/request", shutdown)
                require(reply.get("type") == "response" and reply.get("id") == shutdown["id"] and
                        reply.get("ok") is True, "shutdown response did not acknowledge this owner")
                ack = True
            except (http.client.RemoteDisconnected, ConnectionResetError):
                # The successful owner's shutdown signal may race HTTP response delivery.
                # An absent response is not an ACK; no forceful termination is allowed here.
                pass
            require(proc.wait(timeout=15) == 0, "owner failed to terminate successfully")
            up.d.reap_descendants()  # waitpid only, never signals or kills
            up.r.reaped(proc.pid, *workers)
            require(owned() == before, "shutdown changed persisted state")
            return dict(result, order="ordinary-first" if ordinary_first else "transferred-first",
                        core_pid=proc.pid, storage_worker_pids=sorted(workers),
                        shutdown_response_ack=ack, exit_zero_without_signal=True,
                        storage_reaped=True, nil_refused=True, unauthorized_shutdown_refused=True,
                        two_saved_registry_entries_initially_inactive=True, stock_only_live_after_restore=True)
        finally:
            if proc.poll() is None:
                up.s["reap_on_error"](proc)  # failure-only disposal, never supplies a passing result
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
    results, stock_controls = [], []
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
                stock_controls.append(one(e67, e65, e63, up, oracle, release, lane, True,
                                          stock_baseline=True))
                for order in (True, False):
                    receipt = one(e67, e65, e63, up, oracle, release, lane, order)
                    receipt["backend"] = lane["backend"]
                    results.append(receipt)
                    print(json.dumps(receipt, sort_keys=True), flush=True)
            ids = [r["core_pid"] for r in results]
            require(len(ids) == len(set(ids)) == 4, "not four fresh listener owners")
    finally:
        os.umask(old_mask)
    print(json.dumps(dict(finished=4, ordinary_restore_only=True, desktop_tested=False,
                          core=core["sha256"], worker=worker["sha256"], outcomes=results,
                          stock_controls=stock_controls),
                     sort_keys=True))


if __name__ == "__main__":
    main()
