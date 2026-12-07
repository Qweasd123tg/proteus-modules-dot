#!/usr/bin/env python3
"""E2d51: graceful owner SIGTERM and cold reopen, only for the fixed synthetic E2d46 SQLite fixture."""
import argparse
import errno
import hashlib
import http.client
import importlib.util
import json
import os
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
    a.add_argument("--core-tree", default="47cd90e8d1f8173f112ce54bd94e9e89594b62e8")
    a.add_argument("--core-receipt", type=Path, default=W/"pr11e2ep-stop-stand/core-product.json")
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
        digest = hashlib.sha256(h.canonical_json(v["rows"])).hexdigest()
        require(v["revision"] == h.COMMITTED and len(v["rows"]) == 8 and digest == prior["history_sha256"],
                "independent physical read does not match settled eight rows")
        return v
    baseline = g.witness(p,d,root,custody,pub["launch"])
    before = read("before-owner-term"); rows = before["rows"]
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
        require(v["rows"] == rows and g.witness(p,d,root,custody,pub["launch"]) == baseline,
                "history, donor, sibling or custody changed during shutdown/reopen")
    print("E2D51_OWNER_STOP="+json.dumps(dict(core=cr["sha256"],core_tree=cr["tree"],worker=mr["sha256"],
          selected_uuid=sid,revision=h.COMMITTED,history_rows=8,history_sha256=prior["history_sha256"],
          sessions=summaries,protected_socket_closed=True,independent_post_exit_reads=2,
          new_writes=0,grace_s=STOP_S,installed_general=False),sort_keys=True),flush=True)

if __name__ == "__main__":
    main()
