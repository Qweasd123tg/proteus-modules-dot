#!/usr/bin/env python3
"""E2c1: check nested, flat and declared-but-inert saved profiles on actual local HTTP."""
import argparse
import fcntl
import http.client
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlencode, urlsplit

E0B = "8bc0ffcc43cd0ec5d23ca7f334bf8e82b6dc553ca4281abf559551f826c9e09b"
E2A = "104d813ea89a5ec45023e4a6f6a2a80ade8307277e322d2b0ff3512097ceadf9"
SHAPES = ("nested", "flat", "flat-inert")
EXECUTION_TRAP = "e2c1-execution-trap"
TRAP_WORKFLOW = "fixture-e2c1-workflow"
COMPONENT = "stock-e2b-fixture"
TEST_DIR = "app_server::startup::e2b_native::"
T_PROFILE = TEST_DIR + "fingerprint_fixture_profile"
T_HTTP = TEST_DIR + "saved_genesis_read_only"
T_FIXTURE = "service::handoff::audit::tests::bd_legacy::committed_rows_for_saved_genesis_http"
FLOOR = 2 << 30
LIMIT = 1 << 20
ROLES = ["primary", "assistant"]


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def load_helper(path, expected):
    import hashlib

    chosen = path.resolve(strict=True)
    need(hashlib.sha256(chosen.read_bytes()).hexdigest() == expected, "wrong pinned controller")
    return runpy.run_path(str(chosen))


def profile_bytes(exe, worker_cwd, backend, shape):
    need(shape in SHAPES, "unknown test profile shape")
    leaf = {
        "profile":{"name":"e2b-fixture"},
        "agent_control":{"surface":"none"},
        "tools":{"enabled":[]},
        "permissions":{"mode":"normal"},
        "modules":{"session_storage":backend},
        "components":{COMPONENT:{
            "command":str(exe), "cwd":str(worker_cwd), "env":{"LANG":"C"},
            "handshake_timeout_ms":5000, "exports":{"session_storage":{backend:{"timeout_ms":5000}}}
        }},
    }
    if shape == "flat-inert":
        # This command can only create a marker inside this per-case temporary
        # directory. Any factory startup becomes observable without a network.
        leaf["active_provider"] = "fake"
        leaf["providers"] = {"fake":{"provider":"fake","model":"fake-tool-model","stream":True}}
        leaf["modules"]["workflow"] = TRAP_WORKFLOW
        leaf["components"][EXECUTION_TRAP] = {
            "command":"/usr/bin/touch","args":[str(worker_cwd / "execution-started")],
            "cwd":str(worker_cwd),
            "exports":{"model":{"fake":{}}, "workflow":{TRAP_WORKFLOW:{}}},
        }
    if shape != "nested":
        return json.dumps(leaf, separators=(",", ":"), ensure_ascii=True)
    config = {"agent_control":{"roles":[{
        "name":"primary", "description":"synthetic source scope",
        "config":{"agent_control":{"roles":[{
            "name":"assistant", "description":"synthetic reader scope", "config":leaf
        }]}}
    }]}}
    return json.dumps(config, separators=(",", ":"), ensure_ascii=True)


def stat_tree(h, root):
    entries = {}
    for p in sorted(root.rglob("*")):
        mode = p.lstat().st_mode
        need(stat.S_ISREG(mode) or stat.S_ISDIR(mode), "foreign node in synthetic fixture")
        entries[str(p.relative_to(root))] = h["file_sha"](p) if stat.S_ISREG(mode) else None
    return entries


def redacted_category(path):
    name = Path(path).name
    known = {
        "journal.jsonl","journal.sqlite","conversation.sqlite","prepared-bundle.json",
        "synthetic-profile.json","session.json",".proteus",".proteus-cache","blobs","sessions",
    }
    if name in known:
        return name
    if name.endswith(".storage-control.json"):
        return "stock-control"
    if name.endswith((".lock","-lock")):
        return "lock"
    if name.endswith(("-wal","-shm","-journal")):
        ext = name.rsplit("-",1)[1]
        src = name[:-(len(ext)+1)]
        return (src if src in known else "sqlite") + "-" + ext
    suffix = Path(name).suffix
    return "other" + (suffix if suffix in (".json",".jsonl",".sqlite",".bin",".log") else "")


def diff_trees(before, after):
    from collections import Counter

    groups = Counter()
    missing = object()
    for scope, items in before.items():
        modified = after[scope]
        for path in items.keys() | modified.keys():
            a,b = items.get(path,missing),modified.get(path,missing)
            if a == b:
                continue
            if a is missing:
                change = "added-dir" if b is None else "added-file"
            elif b is missing:
                change = "removed-dir" if a is None else "removed-file"
            elif a is None or b is None:
                change = "node-kind-changed"
            else:
                change = "content-changed"
            groups[f"{scope}/{redacted_category(path)}:{change}"] += 1
    labels = [f"{label}={count}" for label,count in sorted(groups.items())]
    if len(labels) > 20:
        labels = labels[:20] + [f"+{len(labels)-20} other groups"]
    return ",".join(labels) or "none"


def fixture_locks(e2, case, roots):
    """Derive precisely the 2 stock locks and 1 committed receiver lock."""
    config = roots["config_root"]
    receiver = roots["receiver_root"]
    slots = [Path(case[k]["session_dir"]) for k in ("retired","sibling")]
    ownership = json.loads((slots[0].parent / (
        "." + slots[0].name + ".storage-control.json"
    )).read_bytes())["ownership"]
    scope, log = ownership["receiver_scope"], ownership["receiver_log"]
    need(ownership["kind"] == "conversation_committed_v1"
         and ownership["receiver_root"] == str(receiver) and ownership["donor"] == case["retired"]["session"]
         and e2["nonnil_uuid"](scope) and e2["nonnil_uuid"](log), "unexpected synthetic lock binding")
    locks = [("config_root", config, p.parent / ("." + p.name + ".write.lock")) for p in slots]
    locks.append(("receiver_root", receiver, receiver / scope / ("." + log + ".write.lock")))
    paths = {(group,str(lock.relative_to(root))):lock for group,root,lock in locks}
    need(len(paths) == 3, "expected precisely three distinct synthetic lock paths")
    return paths


def lock_snapshot(e2, tree, locks):
    result = {}
    for (group, relative), path in locks.items():
        # An already-existing small single-link regular inode, no path aliases.
        need(path.resolve(strict=True) == path, "unexpected synthetic lock alias")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb", buffering=0) as f:
            m = os.fstat(f.fileno())
            need(stat.S_ISREG(m.st_mode) and m.st_nlink == 1 and 6 <= m.st_size <= 15,
                 "synthetic lock is not a bounded regular PID file")
            raw = f.read(16)
        pid = re.fullmatch(rb"pid=([1-9][0-9]{0,9})\n", raw)
        need(pid and len(raw) == m.st_size and int(pid[1]) <= 0xFFFFFFFF,
             "synthetic lock contents are not canonical PID metadata")
        digest = e2["digest"](raw)
        need(tree[group][relative] == digest, "synthetic lock changed during snapshot")
        result[group,relative] = ((m.st_dev,m.st_ino,m.st_mode,m.st_nlink),digest)
    return result


def pid_only_compare(backend, before, after_http, after_stock, prior, http_locks, stock_locks):
    # Retain every directory entry including all three lock paths. Permit only
    # an in-place validated PID update from the read fence, not an inode swap.
    need(prior.keys() == http_locks.keys() == stock_locks.keys() and len(prior) == 3,
         "synthetic lock path inventory changed")
    for ident in prior:
        need(prior[ident][0] == http_locks[ident][0] == stock_locks[ident][0],
             "synthetic lock inode/type/permissions changed")
    normalized = {scope:dict(data) for scope,data in after_http.items()}
    updated = []
    for (scope, relative),(meta,digest) in prior.items():
        if http_locks[scope,relative][1] != digest:
            normalized[scope][relative] = digest
            updated.append(scope)
    need(before == normalized and after_http == after_stock and http_locks == stock_locks,
         f"{backend} fixture changes beyond read-fence PID metadata: "
         f"HTTP[{diff_trees(before,normalized)}]; stock sibling[{diff_trees(after_http,after_stock)}]")
    return dict(stock_source=updated.count("config_root"), receiver=updated.count("receiver_root"))


def native_fixture(h, e2, exe, cwd, env, backend, shape, profile, effective):
    env = dict(env, PROTEUS_BD_BACKEND=backend, PROTEUS_E2B_EXPORT="1",
               PROTEUS_E2C1_PROFILE_SHAPE=shape,
               PROTEUS_E2B_PROFILE_JSON=profile, PROTEUS_E2B_EFFECTIVE_SHA256=effective)
    out = h["libtest"](exe, T_FIXTURE, cwd, env, ["E0_OWNER_FIXTURE_JSON", "E0_OWNER_FIXTURE_SHA256"])
    raw = out["E0_OWNER_FIXTURE_JSON"].encode()
    need(e2["digest"](raw) == out["E0_OWNER_FIXTURE_SHA256"], "stock fixture integrity pin")
    case = json.loads(raw)
    need(type(case["schema"]) is int and case["schema"] == 1 and case["backend"] == backend
         and case["role_path"] == (ROLES if shape == "nested" else []) and case["permission_mode"] == "normal",
         "wrong stock fixture identity")
    tmp = Path(env["TMPDIR"])
    roots = {k:h["owned_dir"](case[k],tmp) for k in
             ("config_root","workspace_path","prepared_root","receiver_root")}
    need(len(set(roots.values())) == 4 and all(p.parent == tmp and (p.stat().st_mode & 0o077) == 0
                                               for p in roots.values()), "fixture roots not isolated")
    profile_path = roots["config_root"] / "synthetic-profile.json"
    need(profile_path.resolve(strict=True) == profile_path and profile_path.is_file()
         and case["profile_path"] == str(profile_path) and profile_path.read_bytes() == profile.encode()
         and case["profile_sha256"] == e2["digest"](profile.encode())
         and case["effective_profile_sha256"] == effective != case["profile_sha256"],
         "actual fixture profile does not match its external pins")
    slots, ids = [], []
    for k in ("retired","sibling"):
        row = case[k]
        slot = h["owned_dir"](row["session_dir"],roots["config_root"])
        session = row["session"]
        loc = json.loads(session["key"])
        uid = session["session_id"]
        need(e2["nonnil_uuid"](uid) and loc["version"] == 1 and loc["path"] == str(slot)
             and loc["workspace"] == case["workspace_path"]
             and slot.parent.parent == roots["config_root"] / "sessions"
             and re.fullmatch(r"[0-9]{10}", slot.name), "unexpected stock slot identity")
        slots.append(slot)
        ids.append(uid)
    need(slots[0].parent == slots[1].parent and len(set(slots)) == len(set(ids)) == 2,
         "sibling must be an independent slot")
    return case, roots


def parse_ready(line):
    # Only the real local listener's exact IP family and an assigned port.
    obj = json.loads(line)
    need(set(obj) == {"type","origin"} and obj["type"] == "http_ready", "unexpected readiness object")
    url = urlsplit(obj["origin"])
    need(url.scheme == "http" and url.hostname == "127.0.0.1" and url.port
         and url.netloc == f"127.0.0.1:{url.port}" and not (url.path or url.query or url.fragment),
         "ready listener must be the local fixture")
    return url.port


def readiness_line(line):
    # libtest prints the exact test's name on the same stdout line as the
    # first uncaptured output (the native listener writes straight to stdout).
    prefix = f"test {T_HTTP} ... ".encode()
    line = line.removeprefix(prefix)
    if not line.startswith(b"{"):
        return None
    obj = json.loads(line)
    if not isinstance(obj, dict) or obj.get("type") != "http_ready":
        return None
    return parse_ready(line)


def native_status(out, err):
    # Only allowlisted states leave the fixture. Never emit paths, tokens,
    # message content, or raw process output on error.
    known = {
        b"running 1 test": "libtest-started",
        b"app-server HTTP listening": "listener-announced",
        b"unexpected pre-bind refusal": "unexpected-prebind-refusal",
        b"Core profile loaded differently": "profile-pin-refusal",
        b"stock owner observation worker lost": "worker-lost",
        b"stock owner observation timed out": "worker-timeout",
        b"panicked at": "native-panic",
        b"test result: FAILED": "libtest-failed",
        b"test result: ok": "libtest-passed",
    }
    states = [label for phrase, label in known.items() if phrase in out or phrase in err]
    return f"stdout={len(out)} B stderr={len(err)} B states={','.join(states) or 'none'}"


def pump_native(poll, timeout, out, err, stop_at_ready):
    deadline = time.monotonic() + timeout
    buffers = {"out":out,"err":err}
    pending = b""
    while poll.get_map():
        events = poll.select(max(0,deadline-time.monotonic()))
        if not events:
            stage = "readiness" if stop_at_ready else "shutdown"
            raise RuntimeError(f"native HTTP {stage} timed out ({native_status(out, err)})")
        for key,_ in events:
            block = os.read(key.fd,8192)
            if not block:
                poll.unregister(key.fileobj)
                continue
            need(len(out)+len(err)+len(block) <= LIMIT, "oversize native witness output")
            buffers[key.data].extend(block)
            if not stop_at_ready or key.data != "out":
                continue
            pending += block
            while b"\n" in pending:
                line,pending = pending.split(b"\n",1)
                port = readiness_line(line)
                if port is not None:
                    return port
    need(not stop_at_ready, f"Core native witness exited before readiness ({native_status(out, err)})")
    return None


def request(port, method, path, token=None, body=None):
    conn = http.client.HTTPConnection("127.0.0.1",port,timeout=5)
    headers = {"Accept":"application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    raw = None
    if body is not None:
        raw = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    try:
        conn.request(method,path,raw,headers=headers)
        with conn.getresponse() as res:
            bytes_ = res.read(LIMIT+1)
            need(len(bytes_) <= LIMIT, "oversize fixture HTTP reply")
            return res.status,json.loads(bytes_)
    finally:
        conn.close()


def verify_http(port, token, case, msg):
    retired, sibling = (case[k] for k in ("retired","sibling"))
    alias, sid = retired["session_dir"], retired["session"]["session_id"]
    query = "?" + urlencode({"session_dir":alias})
    workspace = case["workspace_path"]

    def ok(method, path, body=None):
        code, data = request(port,method,path,token,body)
        need(code == 200, f"protected {method} {path.split('?')[0]} did not open")
        return data

    def window():
        boot = ok("GET","/bootstrap")
        need(boot == {"cwd":workspace,"session_dir":alias}, "bootstrap lost exact saved alias")
        sessions = ok("GET","/sessions")
        need(len(sessions) == 1 and sessions[0]["session_dir"] == alias and sessions[0]["session_id"] == sid
             and sessions[0]["workspace_path"] == workspace and sessions[0]["message_count"] == 1
             and sessions[0]["activity"]["status"] == "idle", "scoped roster differs from physical slot")
        attach = ok("POST","/resume",{"id":"fixture-reattach","session_dir":alias})
        need(attach.get("type") == "response" and attach.get("id") == "fixture-reattach"
             and attach.get("ok") is True and attach.get("error") is None,
             "read-only reattach command did not complete")
        resumed = attach["output"]
        need(resumed["session_dir"] == alias and resumed["workspace_path"] == workspace
             and resumed["activity"]["status"] == "idle", "read-only reattach was not exact")
        history = ok("GET","/history"+query)
        need(len(history) == 1 and history[0]["message_id"] == msg["id"] and history[0]["role"] == "user"
             and history[0]["text"] == msg["parts"][0]["payload"]["Text"]["text"]
             and history[0]["streaming"] is False, "public history does not project original message")
        view = ok("GET","/conversation"+query)
        need(view["source"]["session_id"] == sid and view["source"]["revision"] == 1
             and view["conversation"] == {"revision":1,"messages":[msg],"model_context":[]}
             and view["projection"] == "conversation", "canonical conversation differs from original journal")
        return boot,sessions,resumed,history,view

    need(request(port,"GET","/bootstrap")[0] == 401, "readiness does not confer session access")
    original = window()
    other = "?" + urlencode({"session_dir":sibling["session_dir"]})
    code,_ = request(port,"GET","/conversation"+other,token)
    need(code in (400,404), "scoped listener unexpectedly exposed ordinary sibling")
    code,_ = request(port,"POST","/send",token,{"id":None,"session_dir":alias,"text":"not admitted"})
    need(code in (403,404,405), "read-only lane admitted a turn")
    need(window() == original, "read-only reads or refused write changed the visible transcript")
    return dict(protected_reads=10, token_required=True, sibling_not_exposed=True,
                send_refused=True, unchanged_view_after_refusals=True)


def run_http(exe, cwd, env, case, msg, shape):
    token = secrets.token_hex(32)
    env = dict(env, PROTEUS_E2C1_PROFILE_SHAPE=shape,
               PROTEUS_E2B_CASE_JSON=json.dumps(case,separators=(",",":")),
               PROTEUS_E2B_HTTP_TOKEN=token)
    cmd = [exe,"--exact",T_HTTP,"--ignored","--nocapture","--test-threads=1"]
    with subprocess.Popen(cmd,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,start_new_session=True,bufsize=0) as proc, selectors.DefaultSelector() as poll:
        try:
            poll.register(proc.stdout,selectors.EVENT_READ,"out")
            poll.register(proc.stderr,selectors.EVENT_READ,"err")
            out,err = bytearray(),bytearray()
            port = pump_native(poll,35,out,err,True)
            outcome = verify_http(port,token,case,msg)
            proc.stdin.write(b"stop\n")
            proc.stdin.close()
            pump_native(poll,10,out,err,False)
            proc.wait(timeout=2)
            all_output = bytes(out)
            need(proc.returncode == 0 and
                 sum(readiness_line(line) is not None for line in all_output.splitlines()) == 1
                 and all_output.count(b"running 1 test") == 1
                 and b"test result: ok. 1 passed; 0 failed; 0 ignored;" in all_output,
                 f"Core native witness failed or did not stop cleanly ({native_status(out,err)})")
            lines = [s.partition(b"E2B_SAVED_JSON=")[2] for s in all_output.splitlines()
                     if b"E2B_SAVED_JSON=" in s]
            need(len(lines) == 1 and json.loads(lines[0]) == {
                "retired_uuid":case["retired"]["session"]["session_id"],
                "sibling_uuid":case["sibling"]["session"]["session_id"],
                "prebind_refusals":2,"profile_loaded":True,"no_model_selected":shape != "flat-inert",
                "ordinary_http_startup_called":False,
            }, "native witness missing verified profile and prebind refusals")
            return dict(**outcome, prebind_refusals=2, declared_model_and_workflow=shape == "flat-inert")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)


def run(h, e2, base, backend, shape, native):
    cwd1, env1 = h["env_of"](base,"fingerprint")
    worker_cwd = h["mkdir"](base / "matched-worker")
    profile = profile_bytes(native["worker"],worker_cwd,backend,shape)
    profile_path = cwd1 / "synthetic-profile.json"
    profile_path.write_text(profile)
    env1.update(PROTEUS_E2B_PROFILE_FILE=str(profile_path), PROTEUS_E2C1_PROFILE_SHAPE=shape)
    pin = h["libtest"](native["core"],T_PROFILE,cwd1,env1,["E2B_EFFECTIVE_SHA256"])["E2B_EFFECTIVE_SHA256"]
    need(re.fullmatch(r"[0-9a-f]{64}",pin) and pin != e2["digest"](profile.encode()),
         "invalid independently computed effective profile pin")
    cwd2, env2 = h["env_of"](base,"producer")
    case, roots = native_fixture(h,e2,native["fixture"],cwd2,env2,backend,shape,profile,pin)
    roots["worker_cwd"] = worker_cwd
    guard = lambda: {k:stat_tree(h,root) for k,root in roots.items()}
    before = guard()
    need(not before["worker_cwd"], "initial worker cwd not empty")
    locks = fixture_locks(e2,case,roots)
    initial_locks = lock_snapshot(e2,before,locks)
    msg = e2["stock_message"](Path(case["retired"]["session_dir"]),
                             case["retired"]["session"]["session_id"],backend)
    cwd3, env3 = h["env_of"](base,"http")
    env3.update(PROTEUS_E2B_WORKER_ELF=str(native["worker"]),PROTEUS_E2B_WORKER_CWD=str(worker_cwd))
    outcome = run_http(native["core"],cwd3,env3,case,msg,shape)
    after_http = guard()
    http_locks = lock_snapshot(e2,after_http,locks)
    with h["worker"](native["worker"],base,"stock",backend) as c:
        row = case["sibling"]
        res = c.call("execute",{"operation":"open","path":row["session_dir"]}).get("result",{})
        need(res.get("result") == "session" and res["descriptor"]["session"] == row["session"],
             "ordinary sibling no longer opens through the stock protocol")
    after_stock = guard()
    stock_locks = lock_snapshot(e2,after_stock,locks)
    lock_updates = pid_only_compare(backend,before,after_http,after_stock,
                                    initial_locks,http_locks,stock_locks)
    need(not after_http["worker_cwd"] and not after_stock["worker_cwd"],
         "a declared execution service launched")
    return dict(**outcome, role_path=case["role_path"], execution_marker_absent=True,
                public_stock_sibling_open=True,
                durable_source_stage_receiver_workspace_unchanged=True,
                diagnostic_lock_pid_updates=lock_updates)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("e0b-controller","e2a-controller","core-elf","fixture-elf","worker-elf","native-lock"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--fixture-sha256",required=True)
    p.add_argument("--core-sha256",required=True)
    p.add_argument("--worker-sha256",required=True)
    args = p.parse_args()
    os.umask(0o077)
    h = load_helper(args.e0b_controller,E0B)
    e2 = load_helper(args.e2a_controller,E2A)
    pins = dict(core=args.core_sha256,fixture=args.fixture_sha256,worker=args.worker_sha256)
    native = {k:h["elf"](getattr(args,k+"_elf"),v) for k,v in pins.items()}
    need(len(set(native.values())) == 3, "native inputs must be distinct artifacts")
    lock_path = args.native_lock.resolve(strict=True)
    with lock_path.open("rb") as lock:
        fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix="proteus-e2c1-") as tmp:
            base, out = Path(tmp).resolve(), {}
            for backend in ("jsonl","sqlite"):
                out[backend] = {}
                group = h["mkdir"](base / backend)
                for shape in SHAPES:
                    need(all(shutil.disk_usage(p).free >= FLOOR for p in (base,lock_path.parent)),
                         "stand below 2 GiB floor")
                    try:
                        out[backend][shape] = run(h,e2,h["mkdir"](group / shape),backend,shape,native)
                    except RuntimeError as exc:
                        raise RuntimeError(f"{backend}/{shape}: {exc}") from exc
        for k, path in native.items():
            h["elf"](path,pins[k])
    print(json.dumps(dict(scope="private-matched-core-saved-profile-shapes-read-http",result="passed",
                          backends=out,native_sha256=pins,ordinary_cli_or_desktop_started=False,
                          writer_continuation_tested=False),sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError,subprocess.SubprocessError,
            http.client.HTTPException) as e:
        print("E2c1 check failed:",str(e) if type(e) is RuntimeError else type(e).__name__,file=sys.stderr)
        sys.exit(1)
