#!/usr/bin/env python3
"""Run existing worker only for blocked entry controls; never send a protocol frame."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CORE_STOCK = ROOT / "pr11e2el-stock/exact-native/proteus"
CORE_SHA = "f8677a2b5943d779ff2a5fdf4c484ac04d7405b246ab3a1337f5f2125bab6f1f"
STAND = ROOT / "pr11e2ez-worker-stand"
TARGET = "ed852b06bffbb1177bbe48f217f770c949b810b4"
BIN = "proteus-session-storage-module"
SO_PEERPIDFD_LINUX = 77


def check(condition, explanation):
    if not condition:
        raise RuntimeError(explanation)


def pin(path, sha):
    check(path.resolve(strict=True) == path and path.is_file() and os.access(path, os.X_OK),
          "noncanonical or nonexecutable pinned file")
    with path.open("rb") as source:
        check(source.read(4) == b"\x7fELF", "not a real ELF")
        source.seek(0)
        check(hashlib.file_digest(source, "sha256").hexdigest() == sha, "ELF digest mismatch")


def worker_receipt():
    receipt_file = STAND / "installed-worker-product.json"
    if not receipt_file.exists():
        raise SystemExit("BLOCKED: missing exact feature-enabled native E2d54 worker build receipt")
    check(receipt_file.resolve(strict=True) == receipt_file and receipt_file.stat().st_size <= 16 * 1024,
          "invalid worker receipt location or size")
    receipt = json.loads(receipt_file.read_text())
    check(receipt["tree"] == TARGET and receipt["binary"] == BIN
          and receipt["profile"]["test"] is False and "private-installed-worker" in receipt["features"]
          and "private-installed-pilot" not in receipt["features"],
          "not the independently built guarded package candidate")
    sha = receipt["sha256"]
    worker = Path(receipt["path"])
    check(re.fullmatch(r"[a-f0-9]{64}",sha) and worker.is_relative_to(STAND / "exact-native")
          and worker.name == BIN, "unsafe worker artifact location")
    pin(worker, sha)
    check(worker.stat().st_size == receipt["bytes"], "artifact length mismatch")
    return worker, sha


def run(worker, cwd, stdin, env, diagnostic):
    p = subprocess.run([worker], cwd=cwd, stdin=stdin, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, start_new_session=True, timeout=4)
    check(p.returncode == 1 and not p.stdout and diagnostic in p.stderr,
          "worker did not reject before any stdout/READY: " + p.stderr[:350].decode(errors="replace"))
    return {"exit": 1, "stdout_bytes": 0, "reason": diagnostic.decode()}


def main():
    check(len(sys.argv) == 1, "no external paths or arguments")
    source, sha = worker_receipt()
    pin(CORE_STOCK,CORE_SHA)
    needed = source.stat().st_size + CORE_STOCK.stat().st_size + 8 * 1024**2
    check(shutil.disk_usage("/tmp").free > 2 * 1024**3 + needed, "insufficient stand headroom")
    with tempfile.TemporaryDirectory(prefix="proteus-e2d54-worker-reject-",dir="/tmp") as tmp:
        root = Path(tmp)
        release = root / "releases/20000101T000000Z-1"
        b = release / "bin"
        b.mkdir(parents=True,mode=0o700)
        core = release / "proteus"
        worker = b / BIN
        for src, dest, expected in [(CORE_STOCK, core, CORE_SHA), (source, worker, sha)]:
            shutil.copyfile(src,dest); dest.chmod(0o700); pin(dest,expected)
        env = {"PATH":"/usr/bin:/bin","HOME":tmp,"LANG":"C","PROTEUS_INTERNAL_RECORD_STORE":"package-selected-sqlite-v1"}
        # Foreign-peer case keeps socket creator alive and never sends even one byte.
        r, w = os.pipe()
        try:
            pipe = run(worker,root,r,env,b"missing installed Core socket peer")
        finally:
            os.close(r); os.close(w)
        with context_pair() as (father, child):
            try:
                fd, = struct.unpack("i", child.getsockopt(socket.SOL_SOCKET,SO_PEERPIDFD_LINUX,4))
                os.close(fd)
            except OSError as exc:
                foreign = {"blocked": "SO_PEERPIDFD unavailable", "errno": exc.errno}
            else:
                foreign = run(worker,root,child,env,b"process image is not in the exact installed release")
        check(not (root/"state").exists(), "denial created installation state")
        print(json.dumps({"scope":"worker-only unbound entry negatives; no Core launch or installed transfers",
                          "worker":sha,"core_not_started":CORE_SHA,"pipe":pipe,"foreign_socket_peer":foreign}))


@contextmanager
def context_pair():
    first, second = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    with first, second:
        yield first, second

if __name__ == "__main__":
    main()
