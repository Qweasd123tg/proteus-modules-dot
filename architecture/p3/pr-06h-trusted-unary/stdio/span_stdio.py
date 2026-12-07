#!/usr/bin/env python3
"""Opt-in worker-only 06h check over bounded, ordinary local component v3 stdio."""
import argparse
import ctypes as C
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import select
import shutil
import signal
import socket
import subprocess
import tempfile
import time

ELF_NAME = "proteus-06h-integer-span-fixture"
BWRAP = "/usr/bin/bwrap"
COMPONENT = "06h-span-stdio-probe"
EXPORT = {"slot": "integer_span", "module_id": "fixture.integer_span"}
METHOD = "integer_span.measure"
BOUND = 16 * 1024


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def local_env(root):
    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "TZ": "UTC"}
    for key, name in {"HOME": "home", "TMPDIR": "tmp", "XDG_CONFIG_HOME": "config",
                      "XDG_CACHE_HOME": "cache", "XDG_DATA_HOME": "data",
                      "XDG_STATE_HOME": "state", "XDG_RUNTIME_DIR": "runtime"}.items():
        env[key] = str(root / name)
    return env


def local_argv(root, elf):
    # Locked-down kernels can reject bwrap; caller must select a separately
    # verified guard, not fall back to an unrestricted launch.
    args = [BWRAP, "--unshare-net", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
            "--die-with-parent", "--cap-drop", "ALL", "--clearenv"]
    for path in ["/usr", "/lib", "/lib64"]:
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    args += ["--dev", "/dev", "--bind", str(root), "/probe",
             "--ro-bind", str(elf), "/span", "--chdir", "/probe/work"]
    for key, value in local_env(Path("/probe")).items():
        args += ["--setenv", key, value]
    return args + ["/span"]


class Cmp(C.Structure):
    _fields_ = [("arg", C.c_uint), ("op", C.c_int), ("value_a", C.c_uint64), ("value_b", C.c_uint64)]


class UnixSocketsOnly:
    """Same deny rule as the sealed 05n baseline; not a filesystem sandbox."""
    def __init__(self):
        lib = self.lib = C.CDLL("libseccomp.so.2", use_errno=True)
        lib.seccomp_init.argtypes = [C.c_uint32]
        lib.seccomp_init.restype = C.c_void_p
        lib.seccomp_syscall_resolve_name.argtypes = [C.c_char_p]
        lib.seccomp_syscall_resolve_name.restype = C.c_int
        lib.seccomp_rule_add_array.argtypes = [C.c_void_p, C.c_uint32, C.c_int, C.c_uint, C.POINTER(Cmp)]
        lib.seccomp_rule_add_array.restype = C.c_int
        lib.seccomp_load.argtypes = [C.c_void_p]
        lib.seccomp_load.restype = C.c_int
        lib.seccomp_release.argtypes = [C.c_void_p]
        self.ctx = lib.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW
        need(self.ctx, "libseccomp initialization failed")
        for name in (b"socket", b"socketpair"):
            nr = lib.seccomp_syscall_resolve_name(name)
            need(nr >= 0 and lib.seccomp_rule_add_array(
                self.ctx, 0x00050000 | errno.EPERM, nr, 1,
                C.byref(Cmp(0, 1, socket.AF_UNIX, 0))) == 0, f"seccomp rule failed: {name}")

    def child(self):
        resource.setrlimit(resource.RLIMIT_FSIZE, (BOUND * 4, BOUND * 4))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        if self.lib.seccomp_load(self.ctx) != 0:
            os._exit(125)
        self.lib.seccomp_release(self.ctx)

    def release(self):
        self.lib.seccomp_release(self.ctx)

    def canary(self, root):
        snippet = """
import errno, socket
for family in socket.AF_INET, socket.AF_INET6:
    try: s = socket.socket(family, socket.SOCK_STREAM)
    except OSError as exc:
        assert exc.errno == errno.EPERM, exc
    else:
        s.close()
        raise AssertionError('unexpected internet socket admission')
a, b = socket.socketpair()
a.close()
b.close()
print('AF_INET and AF_INET6 denied; AF_UNIX socketpair allowed')
"""
        proc = subprocess.run(["/usr/bin/python3", "-I", "-B", "-c", snippet], cwd=root / "work",
                              env=local_env(root), stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=4, preexec_fn=self.child, close_fds=True)
        need(proc.returncode == 0 and proc.stderr == b"" and
             proc.stdout == b"AF_INET and AF_INET6 denied; AF_UNIX socketpair allowed\n",
             f"socket policy control failed: {proc.returncode}: {proc.stderr[:400]!r}")


class Protocol:
    def __init__(self, args, root, guard):
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, bufsize=0, env=local_env(root),
                                     cwd=root / "work", preexec_fn=guard.child if guard else None,
                                     start_new_session=True, close_fds=True)
        self.n = 0
        self.pending = b""
        self.stderr = b""
        self.err_eof = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGKILL)
        self.proc.wait(timeout=5)
        for stream in self.proc.stdin, self.proc.stdout, self.proc.stderr:
            stream.close()

    def readline(self):
        p = self.proc
        deadline = time.monotonic() + 6
        while b"\n" not in self.pending:
            left = deadline - time.monotonic()
            streams = [p.stdout] if self.err_eof else [p.stdout, p.stderr]
            ready = select.select(streams, [], [], max(left, 0))[0]
            need(ready and left > 0, f"stdio timeout: {self.stderr[:400]!r}")
            if p.stderr in ready:
                chunk = os.read(p.stderr.fileno(), 4096)
                self.err_eof = not chunk
                self.stderr += chunk
                need(len(self.stderr) <= BOUND, "stderr limit exceeded")
            if p.stdout in ready:
                chunk = os.read(p.stdout.fileno(), 4096)
                if not chunk:
                    need(not self.pending, "truncated stdout frame")
                    return None
                self.pending += chunk
                need(len(self.pending) <= BOUND, "stdout frame limit exceeded")
        line, self.pending = self.pending.split(b"\n", 1)
        return line

    def send(self, method, params):
        req_id = f"h:1:{self.n}"
        if method != "initialize":
            params = {"export": EXPORT, "lineage": {"root_invocation_id": req_id,
                      "parent_invocation_id": None, "depth": 0}, "params": params}
        self.proc.stdin.write(encode({"jsonrpc": "2.0", "id": req_id, "method": method,
                                      "params": params}))
        self.n += 1
        return req_id

    def response(self, req_id):
        raw = self.readline()
        need(raw is not None, f"missing reply {req_id}: {self.stderr[:400]!r}")
        obj = json.loads(raw)
        need(isinstance(obj, dict) and obj.get("id") == req_id and obj.get("jsonrpc") == "2.0"
             and set(obj) in ({"id", "jsonrpc", "result"}, {"id", "jsonrpc", "error"}),
             f"callback/unsolicited/wrong frame at {req_id}")
        return obj

    def finish(self):
        self.proc.stdin.close()
        need(self.readline() is None, "extra frame after close")
        rc = self.proc.wait(timeout=6)
        tail = self.proc.stderr.read(BOUND + 1)
        need(len(self.stderr) + len(tail) <= BOUND, "stderr limit exceeded")
        return rc, self.stderr + tail


def initialize(version):
    return {"protocol_version": "v3", "component_id": COMPONENT, "exports": [
        {**EXPORT, "contract_version": version, "composition": "select_one", "module_config": {},
         "host_features": []}]}


def measure(proc, values):
    return proc.response(proc.send(METHOD, {"values": values}))


def success(proc, values):
    obj = measure(proc, values)
    want = {"min": min(values), "max": max(values), "count": len(values)}
    actual = obj.get("result")
    need(isinstance(actual, dict) and actual == want
         and all(type(v) is int for v in actual.values()), f"span output mismatch: {obj!r}")
    return want


def probe(root, worker, guard):
    args = [str(worker)] if guard else local_argv(root, worker)
    expected = {"protocol_version": "v3", "component_id": COMPONENT, "exports": [
        {**EXPORT, "contract_version": "v1", "composition": "select_one", "module_features": [],
         "config_schema": None}]}
    with Protocol(args, root, guard) as good:
        initialized = good.response(good.send("initialize", initialize("v1")))
        need(initialized.get("result") == expected, f"wrong manifest: {initialized!r}")
        answers = [success(good, v) for v in ([0], [-8, -2, -2], [2147483647, -2147483648, 9],
                                              [-9] * 64)]
        for values in [], [0] * 65:
            error = measure(good, values).get("error")
            need(isinstance(error, dict) and error.get("code") == -32000
                 and error.get("message") == "integer_span expects 1..=64 values"
                 and error.get("data") is None, f"wrong domain error: {error!r}")
        followup = success(good, [-2, 0, -2])
        rc, stderr = good.finish()
        need(rc == 0 and stderr == b"", f"good exit: {rc}: {stderr!r}")
    with Protocol(args, root, guard) as bad:
        bad.send("initialize", initialize("v2"))
        rc, stderr = bad.finish()
        need(rc != 0 and b"unknown process contract integer_span/v2" in stderr,
             f"expected version refusal, got exit {rc}: {stderr[:400]!r}")
        return {"typed_successes": answers, "domain_refusals": 2, "same_process_followup": followup,
            "unexpected_worker_frames": 0, "observed_host_callback_frames": 0,
            "wrong_version_refused": True, "wrong_version_exit": rc,
            "wrong_version_stderr": stderr.decode("utf-8"), "wrong_version_before_factory_observed": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker", required=True, type=Path)
    p.add_argument("--worker-sha256", required=True)
    p.add_argument("--scratch", required=True, type=Path)
    p.add_argument("--isolation", choices=("bwrap", "seccomp-af-unix"), default="bwrap")
    p.add_argument("--execute", action="store_true",
                   help="opt in to running the separately reviewed, sealed ELF; default verifies files only")
    a = p.parse_args()
    need(a.worker.is_absolute(), "worker path must be absolute")
    worker = a.worker.resolve(strict=True)
    pin = a.worker_sha256
    need(re.fullmatch(r"[a-f0-9]{64}", pin), "require a sealed artifact digest")
    need(worker.name == ELF_NAME and worker.is_file() and os.access(worker, os.X_OK), "wrong worker")
    need(4 <= worker.stat().st_size <= 128 * 1024 * 1024, "unexpected executable size")
    with worker.open("rb") as f:
        need(f.read(4) == b"\x7fELF", "expected ELF")
    need(sha(worker) == pin, "unsealed or stale worker")
    if not a.execute:
        print(json.dumps({"worker_sha256": pin, "native_executed": False}))
        return
    if a.isolation == "bwrap":
        need(Path(BWRAP).is_file() and os.access(BWRAP, os.X_OK), "network namespace launcher missing")
    scratch = a.scratch.resolve(strict=True)
    def check_disk():
        need(shutil.disk_usage(scratch).free >= 2147483648 and
             shutil.disk_usage("/tmp").free >= 562036736, "required disk floors crossed")
    check_disk()
    with tempfile.TemporaryDirectory(prefix="span-stdio-", dir=scratch) as folder:
        root = Path(folder)
        dirs = {"work", "home", "tmp", "config", "cache", "data", "state", "runtime"}
        for name in dirs:
            (root / name).mkdir(mode=0o700)
        guard = UnixSocketsOnly() if a.isolation == "seccomp-af-unix" else None
        try:
            if guard:
                guard.canary(root)
            receipt = probe(root, worker, guard)
        finally:
            if guard:
                guard.release()
        need({str(p.relative_to(root)) for p in root.rglob("*")} == dirs
             and all((root / n).is_dir() and not (root / n).is_symlink() for n in dirs),
             "worker left an unexpected file or changed scratch layout")
        check_disk()
    need(sha(worker) == pin, "worker file changed during probe")
    print(json.dumps({"worker_sha256": pin, "native_executed": True, **receipt,
                      "isolation": a.isolation,
                      "internet_socket_canary_passed": a.isolation == "seccomp-af-unix",
                      "filesystem_sandbox": a.isolation == "bwrap",
                      "persistent_scratch_outputs": 0}, indent=2))


if __name__ == "__main__":
    main()
