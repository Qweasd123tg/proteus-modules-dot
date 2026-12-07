"""Drive the two independently built witnesses without changing their product ABI."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time

cap = 4 << 20

def collect(pipe, events):
    try:
        while line := pipe.readline(cap + 1):
            if len(line) > cap:
                raise ValueError("witness output exceeds fixture cap")
            events.put(line)
    except Exception as exc:
        events.put(exc)
    finally:
        events.put(None)

def next_output(events, deadline):
    timeout = deadline - time.monotonic()
    if timeout <= 0:
        raise TimeoutError("storage witness deadline")
    try:
        line = events.get(timeout=timeout)
    except queue.Empty as exc:
        raise TimeoutError("storage witness deadline") from exc
    if isinstance(line, Exception):
        raise line
    return line


def frame(pipe, obj):
    blob = json.dumps(obj, ensure_ascii=False, separators=(",",":")).encode()
    assert len(blob) < cap
    pipe.write(blob + b"\n")
    pipe.flush()

def emit(line):
    print(line.decode(errors="replace").rstrip(), flush=True)

class Witness:
    def __init__(self, exe, name, env, cwd):
        self.child = subprocess.Popen(
            [exe, "--exact", "--ignored", "--nocapture", "--test-threads=1", name],
            cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        self.events = queue.Queue()
        threading.Thread(target=collect, args=(self.child.stdout, self.events), daemon=True).start()

    def event(self, marker, deadline):
        marker += b"="
        while (line := next_output(self.events, deadline)) is not None:
            if marker in line:
                return json.loads(line.split(marker, 1)[1])
            emit(line)
        raise RuntimeError(f"witness exited without {marker!r}")

    def done(self, deadline):
        passed = False
        while (line := next_output(self.events, deadline)) is not None:
            emit(line)
            passed |= b"1 passed; 0 failed; 0 ignored" in line
            assert b"E2D24_REQ=" not in line and b"E2D24_ACK=" not in line, "extra operation"
        assert self.child.wait(timeout=4) == 0 and passed, "native witness failed"

    def stop(self):
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait(timeout=4)
        if not self.child.stdin.closed:
            self.child.stdin.close()
        self.child.stdout.close()

def run(backend, module_test, core, fixture, ref, legacy):
    core_name = "app_server::http::tests::migrated_text::selected_core_send_waits_for_durable_modules_finish"
    with tempfile.TemporaryDirectory(prefix="proteus-e2d24-") as temp:
        tmp = Path(temp)
        seed_path, trace_path, history_path = (tmp / name for name in ("seed.json","trace.json","history.json"))
        common = {"HOME": temp, "TMPDIR": temp, "PATH": "/usr/bin:/bin"}
        m = Witness(fixture, module_test, dict(common, PROTEUS_TEST_E2D4_BACKEND=backend), tmp)
        c = None
        deadline = time.monotonic() + 90
        try:
            seed = m.event(b"E2D23_SEED", deadline)
            assert seed["boundary"] == {"session_seq":1,"history_revision":3}
            seed_path.write_bytes(json.dumps(seed, ensure_ascii=False).encode())
            env = dict(common, PROTEUS_E2D23_SEED=str(seed_path), PROTEUS_E2D23_TRACE=str(trace_path),
                PROTEUS_E2D23_HISTORY=str(history_path), PROTEUS_TEST_REFERENCE_MODULE=ref,
                PROTEUS_TEST_SESSION_STORAGE_MODULE=legacy)
            c = Witness(core, core_name, env, tmp)
            records = []
            wanted = {"session_seq":2,"history_revision":4}
            for op in ("open", *("fact",)*5, "finish"):
                req = c.event(b"E2D24_REQ", deadline)
                assert req["op"] == op
                records.append(req)
                frame(m.child.stdin, req)
                ack = m.event(b"E2D24_ACK", deadline)
                assert ack["ok"] is True
                if op == "finish":
                    assert ack["owner"] == req["owner"] and ack["predecessor"] == req["predecessor"]
                    assert ack["revision"] == wanted and ack["payload"] == req["payload"]
                else:
                    assert ack == {"ok":True}
                frame(c.child.stdin, ack)
            c.child.stdin.close()
            c.done(deadline)
            assert trace_path.stat().st_size <= cap and history_path.stat().st_size <= cap
            assert json.loads(trace_path.read_bytes()) == records
            frame(m.child.stdin, {"history": json.loads(history_path.read_bytes())})
            m.child.stdin.close()
            result = m.event(b"E2D24_PERSISTED", deadline)
            assert result["facts"] == 5 and result["messages"] == 6 and result["revision"] == wanted
            m.done(deadline)
            print(f"E2d24 backend={backend} synchronous_pair=PASS records=7", flush=True)
        finally:
            if c is not None:
                c.stop()
            m.stop()

def main():
    fixture_test = "service::handoff::audit::tests::e2d4_anchor::serve_actual_core_send_to_published_selection"
    if len(sys.argv) != 5:
        raise SystemExit("usage: run-bridge.py CORE_LIBTEST MODULES_LIBTEST REFERENCE_WORKER LEGACY_STORAGE_WORKER")
    core, fixture, ref, legacy = (str(Path(p).resolve(strict=True)) for p in sys.argv[1:])
    for backend in ("jsonl", "sqlite"):
        run(backend, fixture_test, core, fixture, ref, legacy)

if __name__ == "__main__":
    main()
