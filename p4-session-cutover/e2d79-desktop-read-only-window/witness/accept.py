"""Synthetic transport acceptance. Run only against the adjacent accept.rs built by the stand owner."""
import argparse
import errno
import fcntl
import json
import os
import select
import socket
import subprocess
import tempfile
import time
from pathlib import Path

TOKEN = b"357ca43f-f022-4ceb-8e3b-650007aa2d8f"
READY, REFUSED = b"R\x12\x34", b"F\0\0"
CLEAN, ABNORMAL = b"C\0\0", b"D\0\0"
CASES = ("ready", "reject", "silent", "bad-exit", "bad-command", "spawn-error")


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def until(fn, what):
    deadline = time.monotonic() + 7
    while time.monotonic() < deadline:
        value = fn()
        if value:
            return value
        time.sleep(.01)
    raise RuntimeError("timeout: " + what)


def frame(s):
    data = bytearray()
    while len(data) < 3:
        more = s.recv(3 - len(data))
        check(more, "EOF is not a custody/exit receipt")
        data.extend(more)
    return bytes(data)


def no_receipt_yet(s, proc):
    check(proc.poll() is None, "helper exited while detached worker was live")
    check(not select.select([s], [], [], .12)[0],
          "early terminal bytes/EOF while adopted descendant still live")


def marker(path):
    try:
        return int(path.read_text())
    except FileNotFoundError:
        return None


def identity(pid):
    # Independent observer, not the implementation under test; never signal a PID.
    try:
        row = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return row[0], int(row[1]), int(row[2]), int(row[3]), int(row[19])
    except (FileNotFoundError, ProcessLookupError):
        return None


def adopted(pid, born, parent):
    state = identity(pid)
    check(state and state[4] == born, "lost or recycled detached child")
    check(state[0] not in ("Z", "X"), "detached fixture ended without its gate")
    return state[1] == parent and state[2] == state[3] == pid


def still_same_process(pid, born):
    obj = identity(pid)
    return obj is not None and obj[4] == born


def challenger_can_enter(path):
    # Independent Linux open-file description. This is deliberately NOT a
    # replacement for the application's E76 PilotWriter custody integration.
    with path.open("rb") as other:
        try:
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN):
                return False
            raise


def run(binary, case):
    with tempfile.TemporaryDirectory(prefix="proteus-e79-native-") as tmp:
        root = Path(tmp)
        lock_path = root / "witness-lock"
        a, b = socket.socketpair()
        with lock_path.open("xb") as held, a, b:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            a.settimeout(7)
            proc = subprocess.Popen([str(binary), "--e79-witness", case],
                                    cwd=root, stdin=b, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, close_fds=True)
            b.close()
            try:
                a.sendall(TOKEN)
                if case == "spawn-error":
                    check(frame(a) == REFUSED, "failed spawn not refused")
                    check(a.recv(1) == b"", "failed spawn got terminal evidence")
                    check(proc.wait(timeout=5) != 0, "helper hid ambiguous failure")
                    check(not (root / "leader").exists(), "fixture unexpectedly started")
                    check(not challenger_can_enter(lock_path), "ambiguous startup released lock")
                    return {"case": case, "terminal": None, "custody": "retained"}
                leader = until(lambda: marker(root / "leader"), "leader startup")
                leader_state = identity(leader)
                check(leader_state is not None, "fixture leader missing at startup")
                child = until(lambda: marker(root / "descendant"), "detached fixture startup")
                state = identity(child)
                check(state and state[2] == child and state[3] == child,
                      "fixture child did not form its own session and process group")
                born = state[4]
                if case == "silent":
                    check(not select.select([a], [], [], .12)[0],
                          "wire invented readiness for silent fixture")
                    a.shutdown(socket.SHUT_WR)
                    check(frame(a) == REFUSED, "quiet stop published readiness")
                else:
                    check(frame(a) == (REFUSED if case == "reject" else READY),
                          "unexpected first owned readiness frame")
                    if case == "bad-command":
                        a.sendall(b"!")
                    else:
                        a.shutdown(socket.SHUT_WR)
                    if case in ("ready", "bad-exit"):
                        (root / "release.leader").touch()
                until(lambda: adopted(child, born, proc.pid), "kernel reparent to helper")
                # The helper may still have to wait() the already-dead leader.
                until(lambda: (lambda st: st is None or st[4] != leader_state[4]
                              or st[0] == "Z")(identity(leader)), "leader exited")
                no_receipt_yet(a, proc)
                check(not challenger_can_enter(lock_path), "lock lost on leader exit")
                (root / "release.descendant").touch()
                if case == "bad-command":
                    check(a.recv(1) == b"", "malformed control command returned a receipt")
                    check(proc.wait(timeout=6) != 0, "malformed control not refused")
                    check(not still_same_process(child, born), "child not fully reaped")
                    check(not challenger_can_enter(lock_path), "malformed channel released lock")
                    return {"case": case, "terminal": None, "custody": "retained"}
                want = ABNORMAL if case in ("silent", "reject") else CLEAN
                check(frame(a) == want, "wrong termination class")
                check(not still_same_process(child, born), "terminal receipt before kernel reap")
                check(proc.poll() is None, "fixture failed to separate receipt from helper exit")
                check(not challenger_can_enter(lock_path), "receipt alone released custody")
                (root / "release.helper").touch()
                status = proc.wait(timeout=5)
                check(a.recv(1) == b"", "trailing bytes after terminal receipt")
                if case == "bad-exit":
                    check(status != 0, "negative exit injection not observed")
                    check(not challenger_can_enter(lock_path), "bad helper exit released custody")
                    return {"case": case, "terminal": "C", "custody": "retained"}
                check(status == 0, "helper exit did not confirm its receipt")
                fcntl.flock(held, fcntl.LOCK_UN)
                check(challenger_can_enter(lock_path), "completed witness lock was not released")
                return {"case": case, "terminal": want[:1].decode(), "custody": "released"}
            finally:
                # Fixture-owned gates only; do not signal by PID or kill a process group.
                for name in ["release.leader", "release.descendant", "release.helper"]:
                    (root / name).touch()
                try:
                    a.shutdown(socket.SHUT_WR)
                except OSError:
                    pass
                proc.wait(timeout=16)
                proc.stderr.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("witness_binary", type=Path)
    ap.add_argument("--case", choices=CASES)
    args = ap.parse_args()
    binary = args.witness_binary.resolve(strict=True)
    for scenario in (args.case,) if args.case else CASES:
        print(json.dumps(run(binary, scenario), sort_keys=True), flush=True)
