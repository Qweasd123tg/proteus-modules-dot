"""Bounded stdio check of the isolated Python Model/v14 fixture, not Rust Core."""
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import time

from corpus import MESSAGES, TEXT_BYTES, corpus, encoded

D = Path(__file__).resolve().parent
FIXTURE = D / "src/crates/proteus-core/tests/fixtures/process_model.py"
SUPPORT = D / "src/examples/modules/component_runtime.py"
PIN = {
    FIXTURE: "859917bc6afdbb25fd3eea3d57f31cb53d42a0ced0f89b6e8c7cbc48b68f25d7",
    SUPPORT: "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
    D / "corpus.py": "1ffec7188226563e4eda4e92b00cde2c0d5adf5eb4c700c05d295d4b252393a7",
}
LIMIT = 4 * 1024 * 1024
FRAME = 8 * 1024 * 1024
GEN = 1
IID = "h:1:1"
PING = "h:1:2"
EXPORT = dict(slot="model", module_id="fixture")
DESC = {"adapter_id": "stdlib-fixture"}
MODEL = {"provider": "synthetic", "model": "fixture"}

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def check(ok, detail):
    if not ok:
        raise RuntimeError(detail)

def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMIT, LIMIT))

def run(bad):
    case = D / f"checked-case-{int(bad)}"
    case.mkdir(mode=0o700)
    cfg = corpus(False) | {"text_bytes": TEXT_BYTES}
    dataset = case / "dataset.json"
    dataset.write_bytes(encoded(cfg))
    check(dataset.stat().st_size < 16 * 1024, "dataset must remain compact")
    release, marker = case / "go", case / "marker"
    release.write_text("go\n")
    expected = corpus(True)
    config = dict(mode="approval_pressure", pressure_release=str(release),
                  pressure_dataset=str(dataset), pressure_bad_count=bad,
                  marker=str(marker), descriptor=DESC)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(case), "TMPDIR": str(D / "tmp"),
           "LANG": "C.UTF-8", "TZ": "UTC", "PYTHONDONTWRITEBYTECODE": "1"}
    with (case / "stderr.log").open("xb") as err:
        proc = subprocess.Popen([sys.executable, "-I", "-B", str(FIXTURE)], cwd=case, env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                                start_new_session=True, preexec_fn=limits)
        buf = bytearray()
        fd = proc.stdout.fileno()
        end = time.monotonic() + 15
        def send(**frame):
            frame = encoded({"jsonrpc": "2.0", **frame})
            check(len(frame) < 65536 and proc.poll() is None, "input frame or process bound")
            proc.stdin.write(frame + b"\n")
            proc.stdin.flush()
        def frame():
            while True:
                p = buf.find(10)
                if p != -1:
                    data = bytes(buf[:p])
                    del buf[:p+1]
                    result = json.loads(data)
                    check(result["jsonrpc"] == "2.0", "version")
                    return result, len(data)
                left = end - time.monotonic()
                check(left > 0 and select.select([fd], [], [], left)[0], "frame deadline")
                data = os.read(fd, 65536)
                check(data and len(buf) + len(data) <= FRAME, "EOF or >8 MiB JSON line")
                buf.extend(data)
        def send_call(id, method, params):
            send(id=id, method=method, params={"export": EXPORT,
                 "lineage": {"root_invocation_id": id, "parent_invocation_id": None, "depth": 0},
                 "params": params})
        try:
            send(id="h:1:0", method="initialize", params={"protocol_version": "v3",
                 "component_id": "synthetic-fixture", "exports": [EXPORT | {
                     "contract_version": "v14", "composition": "select_one", "module_config": config,
                     "host_features": []}]})
            hello, _ = frame()
            check(hello["id"] == "h:1:0" and hello["result"]["exports"][0]["contract_version"] == "v14",
                  "normal Model/v14 handshake")
            send_call(IID, "stream", {"request": {"model": MODEL}, "stream": {}})
            actual = []
            for n, event in enumerate(expected["events"]):
                item, _ = frame()
                check(item["id"] == f"m:{GEN}:{n+1}" and item["method"] == "host.model.emit",
                      "callback identity or order")
                check(item["params"] == {"invocation_id": IID, "params": {"sequence": n, "event": event}},
                      "wrong callback DTO")
                actual.append(item["params"]["params"]["event"])
                if n == 0:
                    # The same worker serves a benign request while waiting for the held ACK.
                    send_call(PING, "describe", {"model": MODEL})
                    ping, _ = frame()
                    check(ping["id"] == PING and ping["result"] == DESC, "no independent progress")
                    check(not buf and not select.select([fd], [], [], 0.10)[0] and marker.read_text() == "started",
                          "a second event or delivered marker appeared before ACK")
                send(id=item["id"], result=None)
            terminal, size = frame()
            check(terminal["id"] == IID and set(terminal) == {"jsonrpc", "id", "result"}, "normal terminal")
            result = terminal["result"]
            check(result["event_count"] == len(actual) + int(bad), "event count witness")
            payload = {"events": actual, "terminal": result["terminal"]}
            check(encoded(payload) == encoded(expected) and LIMIT < size < 7*1024*1024,
                  "terminal compared to corpus")
            check(marker.read_text() == str(2 * MESSAGES), "marker written only after ACK")
            proc.stdin.close()
            check(proc.wait(timeout=2) == 0, "worker exit")
            return {"fixture_bytes": dataset.stat().st_size, "received_callbacks": len(actual),
                    "declared_count": result["event_count"], "terminal_frame_bytes": size,
                    "payload_sha256": hashlib.sha256(encoded(payload)).hexdigest(),
                    "separate_describe_while_first_ack_held": True,
                    "no_other_frame_or_marker_before_ack": True,
                    "negative_case_detected_by_local_checker_only": bad}
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=2)
            if not proc.stdin.closed:
                proc.stdin.close()
            proc.stdout.close()

def main():
    start = time.monotonic()
    check(os.statvfs(D).f_bavail * os.statvfs(D).f_frsize > 2**31 + 32*1024*1024, "workspace floor")
    check(os.statvfs("/tmp").f_bavail * os.statvfs("/tmp").f_frsize >= 536*1024*1024, "/tmp floor")
    for f, h in PIN.items():
        check(sha(f) == h, "fixture hash mismatch")
    cases = [run(bad) for bad in (False, True)]
    print(json.dumps(dict(scope="real separated Python Model/v14 subprocess with a test stdio host; not Rust Core or a Workflow/FIFO test",
                tree="bcd32a5a04baf9a814384ca73fad3ce317ebe91c", child_file_limit=LIMIT, frame_limit=FRAME,
                source_sha256={str(f.relative_to(D)): h for f,h in PIN.items()}, cases=cases,
                wall_seconds=round(time.monotonic()-start,3)),indent=2))

if __name__ == "__main__":
    main()
