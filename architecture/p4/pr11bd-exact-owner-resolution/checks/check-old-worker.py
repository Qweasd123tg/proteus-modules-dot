#!/usr/bin/env python3
"""Actual previous SessionStorage worker vs isolated new committed/unmarked slots.
This is a Linux compatibility witness, not an issuer, rollback utility, or UI test.
Only accepts executable inputs, never a user's profile, locator, or receipt.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

TEST = "service::handoff::audit::tests::bd_legacy::committed_stock_rows_for_old_worker"
OLD_SHA = "9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199"
CAP = 1024 * 1024
FLOOR = 2 * 1024**3


def check(condition, msg):
    if not condition:
        raise RuntimeError(msg)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pin(path, sha):
    path = path.resolve(strict=True)
    with path.open("rb") as f:
        check(f.read(4) == b"\x7fELF" and os.access(path, os.X_OK), "expected executable ELF")
    check(re.fullmatch("[a-f0-9]{64}", sha) and digest(path) == sha, "executable SHA mismatch")
    return path


def childdir(root, label):
    p = root / label
    p.mkdir(0o700)
    home, tmp = p / "home", p / "tmp"
    home.mkdir(0o700)
    tmp.mkdir(0o700)
    return p, {"HOME": str(home), "TMPDIR": str(tmp), "PATH": "/usr/bin:/bin", "LANG": "C"}


def in_private_tree(path, root):
    path = Path(path)
    check(path.is_absolute() and path.is_dir() and path == path.resolve(strict=True)
          and path != root and path.is_relative_to(root), "fixture directory not in owned private tree")
    return path


def marker(run, name):
    # libtest may put its 'test ...' prefix and the first marker on the same line.
    hits = [line.split(name, 1)[1] for line in run.splitlines() if line.startswith(name)
            or (line.startswith("test " + TEST + " ... ") and name in line)]
    check(len(hits) == 1, "fixture did not emit exactly one expected marker")
    return hits[0]


def fixture(exe, root, backend):
    p, env = childdir(root, "produce")
    env.update(PROTEUS_BD_BACKEND=backend, PROTEUS_BD_EXPORT="1")
    proc = subprocess.run([exe, "--exact", TEST, "--ignored", "--nocapture", "--test-threads=1"],
                          cwd=p, env=env, capture_output=True, timeout=60)
    check(proc.returncode == 0 and len(proc.stdout) < CAP, "native synthetic fixture failed")
    run = proc.stdout.decode()
    check(len(re.findall(r"^running 1 test$", run, re.M)) == 1 and
          len(re.findall(r"^test result: ok\. 1 passed; 0 failed; 0 ignored;", run, re.M)) == 1,
          "native ignored fixture was not actually executed")
    raw, sha = marker(run, "BD_OLD_FIXTURE_JSON="), marker(run, "BD_OLD_FIXTURE_SHA256=")
    check(hashlib.sha256(raw.encode()).hexdigest() == sha, "synthetic fixture digest mismatch")
    obj = json.loads(raw)
    check(obj["schema"] == 1 and obj["backend"] == backend and obj["role_path"] == ["primary"],
          "unexpected synthetic case identity")
    tmp = Path(env["TMPDIR"])
    workspace = in_private_tree(obj["workspace_path"], tmp)
    config = in_private_tree(obj["config_root"], tmp)
    for role in ("retired", "sibling"):
        entry = obj[role]
        slot = in_private_tree(entry["session_dir"], config)
        key = json.loads(entry["session"]["key"])
        check(key["version"] == 1 and key["path"] == str(slot) and key["workspace"] == str(workspace)
              and re.fullmatch("[0-9]{10}", slot.name) and slot.parent.parent.name == "sessions",
              "fixture key does not name this synthetic stock slot")
    check(obj["retired"]["session_dir"] != obj["sibling"]["session_dir"]
          and obj["retired"]["session"]["session_id"] != obj["sibling"]["session"]["session_id"],
          "control session and marked session must be different")
    return obj


class Worker:
    def __init__(self, child, backend):
        self.p = child
        self.backend = backend
        self.seq = 0

    def exchange(self, method, payload):
        ident = f"h:7:{self.seq}"
        self.seq += 1
        if method == "execute":
            payload = {"export": {"slot":"session_storage", "module_id":self.backend},
                       "lineage": {"root_invocation_id":ident, "parent_invocation_id":None, "depth":0},
                       "params":payload}
        frame = {"jsonrpc":"2.0", "id":ident, "method":method, "params":payload}
        self.p.stdin.write(json.dumps(frame).encode() + b"\n")
        self.p.stdin.flush()
        end = time.monotonic() + 10
        line = bytearray()
        with selectors.DefaultSelector() as poll:
            poll.register(self.p.stdout, selectors.EVENT_READ)
            while not line.endswith(b"\n"):
                check(bool(poll.select(max(0.0, end - time.monotonic()))), "old worker timeout")
                part = os.read(self.p.stdout.fileno(), 16384)
                check(part and len(line) + len(part) <= CAP, "old worker returned invalid frame size")
                line.extend(part)
        data = json.loads(line)
        check(data.get("jsonrpc") == "2.0" and data.get("id") == ident and
              (("result" in data) != ("error" in data)), "old worker reply identity/shape mismatch")
        return data

    def start(self):
        binding = {"slot":"session_storage", "module_id":self.backend, "contract_version":"v2",
                   "composition":"select_one", "module_config":{}, "host_features":[]}
        res = self.exchange("initialize", {"protocol_version":"v3", "component_id":"bd-proof",
                                           "exports":[binding]}).get("result", {})
        check(res.get("protocol_version") == "v3" and res.get("component_id") == "bd-proof"
              and len(res.get("exports", [])) == 1 and all(res["exports"][0].get(k) == binding[k]
                  for k in ("slot","module_id","contract_version","composition")),
              "old worker did not acknowledge expected typed export")

    def op(self, operation, **kw):
        return self.exchange("execute", {"operation":operation, **kw})


def old_run(exe, root, case, backend):
    p, env = childdir(root, "old")
    marked, stock = case["retired"], case["sibling"]
    slot = Path(marked["session_dir"])
    # Test-only observation: old-failure response must protect the *same* persisted owner.
    control = slot.parent / f".{slot.name}.storage-control.json"
    def contents():
        check(stat.S_ISREG(control.lstat().st_mode), "missing committed control")
        inventory = {}
        for f in sorted(slot.rglob("*")):
            check(not f.is_symlink() and (f.is_file() or f.is_dir()), "unexpected synthetic file")
            inventory[str(f.relative_to(slot))] = digest(f) if f.is_file() else None
        return digest(control), inventory
    initial = contents()
    check(initial[1] and json.loads(control.read_bytes())["ownership"]["kind"] == "conversation_committed_v1",
          "synthetic retired stock slot lacks committed owner")
    with subprocess.Popen([exe], cwd=p, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, bufsize=0) as child:
        try:
            worker = Worker(child, backend)
            worker.start()
            healthy = worker.op("open", path=stock["session_dir"]).get("result", {})
            check(healthy.get("result") == "session" and
                  healthy["descriptor"]["session"] == stock["session"], "old control open failed")
            writer = worker.op("acquire_writer", session=stock["session"]).get("result", {})
            check(writer.get("result") == "writer" and writer["lease"]["session"] == stock["session"],
                  "old control writer acquisition failed")
            for key in ("token", "generation"):
                uuid.UUID(writer["lease"][key])
            check(worker.op("release_writer", lease=writer["lease"]).get("result") == {"result":"done"},
                  "old control writer release failed")
            for op, params in (("open", {"path":marked["session_dir"]}),
                               ("acquire_writer", {"session":marked["session"]})):
                error = worker.op(op, **params).get("error", {})
                check(error.get("code") == -32000 and
                      "unknown field `ownership`" in error.get("message",""),
                      "old marked " + op + " did not refuse on ownership schema")
            child.stdin.close()
            check(child.wait(timeout=10) == 0, "old worker failed to exit cleanly")
        finally:
            if child.poll() is None:
                child.kill()
    check(contents() == initial, "old worker altered marked control or donor slot files")
    return {"ordinary_open_acquire_release":"passed", "marked_open":"unknown ownership field",
            "marked_acquire":"unknown ownership field", "marked_control_and_donor_bytes_unchanged": True}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--modules-elf", type=Path, required=True)
    ap.add_argument("--modules-sha256", required=True)
    ap.add_argument("--old-elf", type=Path, required=True)
    ap.add_argument("--native-lock", type=Path, help="shared stand lock; omit only when caller owns it")
    args = ap.parse_args()
    os.umask(0o077)
    modules = pin(args.modules_elf, args.modules_sha256)
    old = pin(args.old_elf, OLD_SHA)
    data = {}
    with contextlib.ExitStack() as stack:
        if args.native_lock is not None:
            lock = stack.enter_context(args.native_lock.open("ab"))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        base = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="proteus-bd-"))).resolve()
        for backend in ("jsonl", "sqlite"):
            check(min(shutil.disk_usage(x).free for x in (base, modules.parent)) > FLOOR, "2 GiB floor")
            lane = base / backend
            lane.mkdir(0o700)
            case = fixture(modules, lane, backend)
            data[backend] = old_run(old, lane, case, backend)
    print(json.dumps({"schema":"bd-stock-compat-v1", "old_worker_sha256":OLD_SHA,
                      "fixture_libtest_sha256":args.modules_sha256, "cases":data}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
        # Raw Paths in fixture/worker outputs are intentionally not published.
        print("BD witness failed:", str(error) if isinstance(error, RuntimeError) else type(error).__name__,
              file=sys.stderr)
        sys.exit(1)
