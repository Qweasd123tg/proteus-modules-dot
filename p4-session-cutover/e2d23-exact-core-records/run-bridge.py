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

def run(backend, module_test, core, fixture, ref, legacy):
    with tempfile.TemporaryDirectory(prefix="proteus-e2d23-") as temp:
        tmp = Path(temp)
        seed_path, trace_path = tmp / "seed.json", tmp / "trace.json"
        common = {"HOME": temp, "TMPDIR": temp, "PATH": "/usr/bin:/bin"}
        history_path = tmp / "history.json"
        case_env = dict(common, PROTEUS_TEST_E2D4_BACKEND=backend)
        args = ["--exact", "--ignored", "--nocapture", "--test-threads=1"]
        with subprocess.Popen([fixture, *args, module_test], cwd=tmp, env=case_env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT) as mod:
            lines = queue.Queue()
            threading.Thread(target=collect, args=(mod.stdout, lines), daemon=True).start()
            deadline = time.monotonic() + 180
            try:
                while (line := next_output(lines, deadline)) is not None:
                    if b"E2D23_SEED=" in line:
                        seed = json.loads(line.split(b"E2D23_SEED=", 1)[1])
                        assert seed["boundary"]["session_seq"] == 1
                        seed_path.write_bytes(json.dumps(seed, ensure_ascii=False).encode())
                        break
                    print(line.decode(errors="replace").rstrip(), flush=True)
                else:
                    raise RuntimeError("storage witness returned without seed")
                core_env = dict(
                    common, PROTEUS_E2D23_SEED=str(seed_path),
                    PROTEUS_E2D23_TRACE=str(trace_path), PROTEUS_E2D23_HISTORY=str(history_path),
                    PROTEUS_TEST_REFERENCE_MODULE=ref,
                    PROTEUS_TEST_SESSION_STORAGE_MODULE=legacy,
                )
                name = "app_server::http::tests::migrated_text::capture_selected_core_send_for_durable_fixture"
                captured = subprocess.run([core, *args, name], cwd=tmp, env=core_env,
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                          timeout=90)
                print(captured.stdout.decode(errors="replace"), flush=True)
                assert captured.returncode == 0 and b"1 passed; 0 failed" in captured.stdout
                assert trace_path.stat().st_size <= cap
                raw_trace = trace_path.read_bytes()
                trace = json.loads(raw_trace)
                records = trace if isinstance(trace, list) else trace["records"]
                names = [entry["op"] for entry in records]
                assert names == ["open", *("fact",)*5, "finish"], names
                for entry in records[:7]:
                    assert isinstance(entry["payload"], str) and entry["payload"]
                assert history_path.stat().st_size <= cap
                history = json.loads(history_path.read_bytes())
                # Frame the exchange, keeping every recorded payload string unchanged.
                blob = json.dumps({"records":records, "history":history}, ensure_ascii=False, separators=(",",":")).encode()
                assert len(blob) < cap
                mod.stdin.write(blob + b"\n")
                mod.stdin.close()
                out = bytearray()
                persisted = []
                while (line := next_output(lines, deadline)) is not None:
                    out.extend(line)
                    if b"E2D23_PERSISTED=" in line:
                        persisted.append(json.loads(line.split(b"E2D23_PERSISTED=", 1)[1]))
                    print(line.decode(errors="replace").rstrip(), flush=True)
                assert mod.wait(timeout=4) == 0 and b"1 passed; 0 failed" in out
                result, = persisted
                assert result["facts"] == 5 and result["messages"] == 6
                assert result["revision"] == {"session_seq":2,"history_revision":4}
                print(f"E2d23 backend={backend} native_pair=PASS records=7", flush=True)
            finally:
                if mod.poll() is None:
                    mod.kill()

def main():
    fixture_test = "service::handoff::audit::tests::e2d4_anchor::apply_actual_core_send_to_published_selection"
    if len(sys.argv) != 5:
        raise SystemExit("usage: run-bridge.py CORE_LIBTEST MODULES_LIBTEST REFERENCE_WORKER LEGACY_STORAGE_WORKER")
    core, fixture, ref, legacy = (str(Path(p).resolve(strict=True)) for p in sys.argv[1:])
    for backend in ("jsonl", "sqlite"):
        run(backend, fixture_test, core, fixture, ref, legacy)

if __name__ == "__main__":
    main()
