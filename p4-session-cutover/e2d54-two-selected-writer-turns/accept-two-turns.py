#!/usr/bin/env python3
"""E2d54: two sequential writes on the fixed disposable E2d46 fixture; advances its synthetic journal."""
import argparse
import errno
import hashlib
import http.client
import importlib.util
import json
import os
import re
from pathlib import Path
import secrets
import select
import signal
import socket
import stat
import subprocess
import tempfile
import time
import uuid
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
W = HERE.parent
E46 = W / "pr11e2ek-pair"
INPUT = W / "pr11e2ei-stand/pair-pilot-input.json"
DEPS_SHA = "3483bf34ab74b910164a34600f61ecd6c225d52969b7055eaf30ab5d74f8b48f"
RECEIPT_SHA = "c7494ec90f61967b2acfdaaefaa8f8ae546b4bd5fc6bc180fe9bd74b0ff88ea5"
STOP_S = 3.0
FIRST_ID, SECOND_ID = "e2d54-first", "e2d54-second"
FIRST_TEXT, SECOND_TEXT = "first same-owner proof E2d54", "second same-owner proof E2d54"
NEXT = ({"session_seq": 4, "history_revision": 6}, {"session_seq": 5, "history_revision": 7})

def require(condition, error):
    if not condition:
        raise RuntimeError(error)

def deps():
    path = E46 / "run-later.py"
    require(hashlib.sha256(path.read_bytes()).hexdigest() == DEPS_SHA, "E2d46 helpers changed")
    spec = importlib.util.spec_from_file_location("e2d46_helpers", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--execute-nonshipping-synthetic-pair", action="store_true")
    a.add_argument("--core-tree", default="f884ebae0b283efe548d34788a7b035e23a77a43")
    a.add_argument("--core-receipt", type=Path, default=W/"pr11e2es-two-turn-stand/core-product.json")
    args = a.parse_args()
    if not args.execute_nonshipping_synthetic_pair:
        a.error("explicit disposable fixture flag is required")
    os.umask(0o077)
    h = deps()
    g = h.pinned_module(W/"pr11e2eg-public/sealed_genesis_controller.py", h.SEALED, "sealed")
    f = h.pinned_module(W/"pr11e2ea-public/product_smoke.py", h.SMOKE, "product_smoke")
    d = g.load_durable(W/"pr11e2dz-public/durable_controller.py")
    p = d.previous(W/"pr11e2du-public/controller.py")
    d.own_descendants()
    prior_log = E46 / "accept-later.log"
    require(h.sha(prior_log) == RECEIPT_SHA, "prior physical receipt changed")
    prefix = "E2D46_LATER_PILOT_PAIR="
    prior = json.loads(prior_log.read_text().removeprefix(prefix))
    require(prior["history"] == [6, 8] and prior["after"] == h.COMMITTED, "wrong initial committed phase")
    data = h.read_json(INPUT)
    root = Path(data["root"])
    require(root.parent == Path("/tmp") and root.name.startswith("proteus-e2d44-pilot-")
            and root.resolve(strict=True) == root and root.is_dir() and root.stat().st_uid == os.getuid()
            and stat.S_IMODE(root.stat().st_mode) == 0o700, "not the fixed private disposable root")
    cm = h.under(root, data["core_manifest"])
    mm = h.under(root, data["manifest"])
    require(h.sha(cm) == data["core_manifest_sha256"] and h.sha(mm) == data["sha256"], "fixture manifests changed")
    c, m = h.read_json(cm), h.read_json(mm)
    require(all(c[k] == m[k] for k in ("scratch","init","target")) and Path(c["scratch"]) == root,
            "different physical targets")
    init, target = c["init"], c["target"]
    sid = target["expected_session_id"]
    require(init["backend"] == "sqlite" and str(uuid.UUID(sid)) == sid, "not the selected SQLite session")
    work, profile = h.under(root, init["workspace"]), h.under(root, init["profile"]["path"])
    saved, stock = h.under(root, c["saved"]), h.under(root, data["stock_executable"])
    temp = h.under(root, str(root/"temp")); custody = h.under(root, str(temp/"custody"))
    require(stock == root/"bin/proteus-session-storage-module" and stock == Path(c["stock_component"]["command"])
            and saved == Path(data["saved"]) and h.sha(profile) == init["profile"]["file_sha256"]
            and h.under(root, m["custody"]) == custody/d.SUBDIR, "unexpected profile, worker or custody")
    pubpath = h.under(root, data["published"])
    pub = p.record(pubpath.parent, pubpath.name)
    require(pub["init"] == init and pub["request"] == target, "selector identity differs")
    core, cr = h.elf_receipt(args.core_receipt, "proteus", "Core", data["core_manifest_sha256"], args.core_tree)
    _, mr = h.elf_receipt(E46/"modules-product.json", "proteus-session-storage-module", "Modules",
                          data["sha256"], prior["modules_tree"])
    require(cr["sha256"] != prior["core"] and h.sha(stock) == mr["sha256"] == prior["worker"],
            "old Core or a different worker was supplied")
    rr = h.read_json(W/"pr11e2ej-stand/fixture.json")
    require(rr["exit"] == 0 and rr["sha256"] == prior["reader"], "reader provenance changed")
    reader = f.pinned_elf(Path(rr["path"]), rr["sha256"])
    env = dict(PATH="/usr/bin:/bin", LANG="C", HOME=str(root/"home"), TMPDIR=str(temp))
    def read(stage):
        require(not h.active_fixture_processes(root,stock), "fixture still has a live owner")
        v = h.physical_read(d,p,reader,temp,stage,init,target,init["profile"]["effective_sha256"])
        return v
    baseline = g.witness(p,d,root,custody,pub["launch"])
    before = read("before-two-turn"); rows = before["rows"]
    require(before["revision"] == h.COMMITTED and len(rows) == 8
            and hashlib.sha256(h.canonical_json(rows)).hexdigest() == prior["history_sha256"],
            "refuse to write without the exact eight-row E2d46 baseline")
    binding = pub["launch"]["binding"]
    def observe(revision, expected):
        # New bounded read-only stock process, no stdin/predecessor/receipt
        # passed. Do not reap all descendants while the writer is intentionally live.
        obs_env = dict(env, PROTEUS_INTERNAL_RECORD_STORE="package-selected-sqlite-pilot-inspect-v1")
        result = f.probe("independent installed pilot observation", [str(stock)], work, obs_env)
        require(result["exit"] == 0, "read-only physical observation failed")
        line, = result["stdout"].splitlines()
        value = json.loads(line)
        seed = value["seed"]
        require(value["phase"] == "progress"
                and re.fullmatch(r"[0-9a-f]{64}", value["head_sha256"])
                and seed["binding"] == binding and seed["terminal"]["current"] == revision
                and seed["state"]["usage"]["session_id"] == sid
                and seed["state"]["conversation"]["revision"] == revision
                and seed["state"]["conversation"]["messages"] == expected,
                "physical head differs from exact scoped conversation")
        return value
    observations = [observe(h.COMMITTED, rows)]
    node_pids = {before["pid"]}
    q = urlencode({"session_dir": str(saved)})
    summaries = []
    def cmd(selected,token):
        return [str(core),"--config",str(profile),"--cwd",str(work),"--resume-session",str(saved),
                "--expect-session-id",selected,"server","http","--host","127.0.0.1","--port","0",
                "--token",token,"--ready-stdout"]
    bad = f.probe("wrong selected UUID", cmd(str(uuid.uuid4()),secrets.token_hex(32)), root, env)
    require(bad["exit"] > 0 and f.ready_port(bad["stdout"]) is None
            and "not the build-pinned synthetic pilot" in bad["stderr"],"wrong UUID did not fail before ready")
    d.reap_descendants()
    for stage in ("first","cold-reopen"):
        require(not h.active_fixture_processes(root, stock), "previous owner still running")
        token = secrets.token_hex(32)
        with tempfile.TemporaryFile(dir=root) as stdout, tempfile.TemporaryFile(dir=root) as stderr:
            child = subprocess.Popen(cmd(sid,token),cwd=work,env=env,stdout=stdout,stderr=stderr,
                                     stdin=subprocess.DEVNULL,start_new_session=True)
            held = None; worker = None; worker_fd = None
            try:
                end = time.monotonic()+15
                while (port := f.ready_port(f.capture(stdout))) is None:
                    if child.poll() is not None or time.monotonic() >= end:
                        detail = f.capture(stderr)[-1400:].replace(token, "<redacted>")
                        raise RuntimeError(f"{stage}: missing ready: {detail}")
                    time.sleep(.02)
                worker, = h.worker_descendants(child.pid,stock)
                require(os.getpgid(child.pid) == child.pid and os.getsid(child.pid) == child.pid
                        and os.getsid(worker) == child.pid and os.getpgid(worker) != child.pid,
                        "worker would directly receive owner group signal")
                worker_fd = os.pidfd_open(worker)
                exited = select.poll(); exited.register(worker_fd, select.POLLIN)
                require(not exited.poll(0), "worker exited before owner shutdown")
                require(h.request(port,"GET","/history?"+q)[0] == 401, "listener accepted anonymous history read")
                held = http.client.HTTPConnection("127.0.0.1",port,timeout=5)
                held.request("GET","/conversation?"+q,headers={"Authorization":"Bearer "+token})
                response = held.getresponse()
                raw = response.read(h.LIMIT+1)
                require(response.status == 200 and 0 < len(raw) <= h.LIMIT and held.sock is not None,
                        "protected conversation is not a live keep-alive connection")
                body = json.loads(raw)
                require(body["source"]["session_id"] == sid and body["conversation"]["messages"] == rows,
                        "selected live history differs from physical oracle")
                if stage == "first":
                    def send(message_id, text):
                        status, reply = h.request(port, "POST", "/send", token,
                                                  dict(id=message_id, text=text, session_dir=str(saved)))
                        require(status == 200, "selected send returned non-success HTTP status")
                        return reply
                    def live():
                        status, view = h.request(port, "GET", "/conversation?"+q, token)
                        require(status == 200 and view["source"]["session_id"] == sid,
                                "selected conversation UUID changed")
                        return view["conversation"]["messages"]
                    for seq, (msg_id, text, revision) in enumerate(zip(
                        (FIRST_ID, SECOND_ID), (FIRST_TEXT, SECOND_TEXT), NEXT
                    )):
                        sent = send(msg_id, text)
                        require(sent.get("ok") is True, f"selected send #{seq+1} rejected: {sent.get('error')!r}")
                        updated = live()
                        h.turn_rows(rows, updated, text)
                        require(child.poll() is None and h.worker_descendants(child.pid,stock) == {worker}
                                and not exited.poll(0), "selected writer generation changed between sends")
                        snapshot = observe(revision, updated)
                        old_seed, new_seed = observations[-1]["seed"], snapshot["seed"]
                        old_head, new_head = old_seed["terminal"], new_seed["terminal"]
                        require(new_head["predecessor"] == old_head["current"]
                                and all(new_head["owner"][k] != old_head["owner"][k] for k in
                                        ("opened_id","execution_id","terminal_operation_id"))
                                and new_head["record_sha256"] != old_head["record_sha256"]
                                and new_head["body_sha256"] != old_head["body_sha256"]
                                and new_seed["confirmed_prefix_sha256"] != old_seed["confirmed_prefix_sha256"]
                                and new_seed["base_seal_sha256"] == old_seed["base_seal_sha256"]
                                and new_seed["source_cutoff"] == old_seed["source_cutoff"]
                                and snapshot["head_sha256"] != observations[-1]["head_sha256"],
                                "confirmed physical predecessor/owner chain did not advance exactly once")
                        observations.append(snapshot)
                        rows = updated
                        if seq == 0:
                            repeated = send(FIRST_ID, FIRST_TEXT)
                            require(repeated.get("ok") is False
                                    and "already handled this request id" in repeated.get("error","")
                                    and live() == rows and observe(revision,rows) == snapshot,
                                    "repeated request advanced or did not match the live admission guard")
                    exhausted = send("e2d54-beyond-pilot", "must not write")
                    require(exhausted.get("ok") is False and live() == rows
                            and observe(NEXT[-1], rows) == observations[-1],
                            "a third fresh request advanced the bounded pilot")
                # Exactly one desktop-style signal. Never signal the worker group in the success path.
                start = time.monotonic()
                os.killpg(child.pid, signal.SIGTERM)
                rc = child.wait(timeout=STOP_S)
                elapsed = time.monotonic()-start
                require(rc == 0 and elapsed < STOP_S, f"owner exit={rc} elapsed={elapsed:.3f}s")
                require(exited.poll(max(0,int((STOP_S-elapsed)*1000))), "worker survived owner grace period")
                d.reap_descendants()
                p.reaped(child.pid,worker)
                require(held.sock.recv(1) == b"", "existing HTTP connection not closed")
                with socket.socket() as check:
                    check.settimeout(1)
                    require(check.connect_ex(("127.0.0.1",port)) == errno.ECONNREFUSED,"listener still reachable")
                summaries.append(dict(stage=stage,owner=child.pid,worker=worker,owner_exit=rc,
                                      owner_exit_ms=round(1000*elapsed),worker_exited_before_escalation=True))
            finally:
                if held is not None:
                    held.close()
                # Emergency-only cleanup confined to the processes started by this run. A
                # failure above propagates; fallback never supplies a passing observation.
                f.reap_on_error(child)
                if worker_fd is not None:
                    try:
                        if not exited.poll(0):
                            signal.pidfd_send_signal(worker_fd,signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    finally:
                        os.close(worker_fd)
                d.reap_descendants()
        v = read(stage+"-after-term")
        require(len({child.pid,worker,v["pid"]}-node_pids) == 3, "expected independent process identities")
        node_pids.update([child.pid,worker,v["pid"]])
        require(v["rows"] == rows and v["revision"] == NEXT[-1]
                and observe(NEXT[-1],rows) == observations[-1]
                and g.witness(p,d,root,custody,pub["launch"]) == baseline,
                "history, donor, sibling or custody changed during shutdown/reopen")
    print("E2D54_SELECTED_TWO_TURNS="+json.dumps(dict(
          core=cr["sha256"],core_tree=cr["tree"],worker=mr["sha256"],selected_uuid=sid,
          confirmed_heads=[o["seed"]["terminal"] for o in observations],
          confirmed_prefix_sha256=[o["seed"]["confirmed_prefix_sha256"] for o in observations],
          history_rows=[8,10,12],history_sha256=hashlib.sha256(h.canonical_json(rows)).hexdigest(),
          sessions=summaries,duplicate_local_request_and_third_refused=True,
          reread_before_second=True,protected_socket_closed=True,independent_post_exit_reads=2,
          new_writes=2,grace_s=STOP_S,installed_general=False),sort_keys=True),flush=True)

if __name__ == "__main__":
    main()
