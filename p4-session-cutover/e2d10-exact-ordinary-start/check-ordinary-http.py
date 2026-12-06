#!/usr/bin/env python3
"""Start production Proteus only in disposable native E2d6 sibling sessions."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import tempfile
import time
from urllib.parse import urlencode
import uuid

STORAGE_SHA = "7c8ed27b4b0ea2f6d88c202a1f3ac8deada050d77f5d5648041ed83940be59f7"
REF_SHA = "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"
PRODUCER_SHA = "1a6f505f59f50c6419714411de6f3918a44f1f17c45e13f2a22b708af5a92ae5"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def checked_elf(path, digest):
    path = Path(path).resolve(strict=True)
    with path.open("rb") as f:
        check(f.read(4) == b"\x7fELF", "expected native ELF")
        f.seek(0)
        check(hashlib.file_digest(f, "sha256").hexdigest() == digest, "native executable SHA mismatch")
    return path


def owned(path, parent, directory=True):
    path = Path(path)
    check(path != parent and path.is_relative_to(parent) and path.resolve(strict=True) == path
          and path.stat().st_uid == os.getuid()
          and (path.is_dir() if directory else path.is_file()), "foreign fixture object")
    return path


def request(port, token, path, data=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=6)
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    try:
        conn.request("GET" if data is None else "POST", path, None if data is None else json.dumps(data), headers)
        response = conn.getresponse()
        body = response.read(1_000_001)
        check(response.status == 200 and len(body) <= 1_000_000, "HTTP failure " + str(response.status) + " " + path)
        return json.loads(body)
    finally:
        conn.close()


def launch(core, profile, work, slot, sid, lane, mode):
    token = secrets.token_hex(32)
    target = slot
    expect = []
    if mode == "absent":
        target = next(slot.parent / str(n) for n in range(2000000000, 2000000100)
                      if not (slot.parent / str(n)).exists())
    if mode != "legacy":
        wrong = str(uuid.uuid4())
        check(wrong != sid, "test ID collision")
        expect = ["--expect-session-id", wrong if mode == "wrong-id" else sid]
    args = [core, "--config", profile, "--cwd", work, "--resume-session", target, *expect,
            "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "HOME": str(lane), "TMPDIR": str(lane)}
    # If the strict branch accidentally falls through, there is a real good session to open.
    if mode in {"wrong-id", "absent"}:
        env["PROTEUS_HTTP_PREFERRED_SESSION"] = str(slot)
    numeric_slots = lambda: {p.name for p in slot.parent.iterdir() if p.is_dir() and p.name.isdigit()}
    before = numeric_slots()
    with tempfile.TemporaryFile(dir=lane) as out, tempfile.TemporaryFile(dir=lane) as err:
        proc = subprocess.Popen(args, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                start_new_session=True)
        def capture(f):
            n = os.fstat(f.fileno()).st_size
            check(n < 2**20, "excessive startup output")
            return os.pread(f.fileno(), n, 0).decode(errors="replace")
        def ready():
            rows = []
            for line in capture(out).split("\n")[:-1]:
                if line.startswith("{"):
                    obj = json.loads(line)
                    if obj.get("type") == "http_ready":
                        rows.append(obj)
            return rows
        try:
            if mode in {"wrong-id", "absent"}:
                deadline = time.monotonic() + 25
                while proc.poll() is None:
                    check(not ready() and time.monotonic() < deadline,
                          f"{mode}: unexpectedly ready or timed out before clean refusal")
                    time.sleep(0.025)
                code = proc.returncode
                text = capture(err)
                check(code > 0 and bool(text.strip()) and not ready() and "HTTP listening" not in capture(out),
                      f"{mode}: startup unexpectedly succeeded or did not fail cleanly")
                check(numeric_slots() == before and (mode != "absent" or not target.exists()),
                      f"{mode}: fallback slot unexpectedly created")
                if mode == "wrong-id":
                    check("saved chat no longer matches the selected session ID" in text,
                          "wrong ID: startup did not reject the asserted identifier")
                return {"mode": mode, "nonzero_exit": code, "ready_records": 0, "unchanged_slot_set": True,
                        "rejection": "selected-session-ID mismatch" if mode == "wrong-id" else "absent target refused"}
            deadline = time.monotonic() + 25
            while not (rows := ready()):
                check(proc.poll() is None and time.monotonic() < deadline,
                      f"{mode}: readiness missing: " + capture(err)[-1600:].replace(token, "<test-token>"))
                time.sleep(0.025)
            check(len(rows) == 1 and set(rows[0]) == {"type","origin"}, "malformed readiness")
            m = re.fullmatch(r"http://127\.0\.0\.1:(\d+)", rows[0]["origin"])
            check(m is not None and 1 <= int(m[1]) <= 65535, "unexpected listener")
            port = int(m[1])
            boot = request(port, token, "/bootstrap")
            check(boot.get("cwd") == str(work) and boot.get("session_dir") == str(slot), "bootstrap changed target")
            view = request(port, token, "/conversation?" + urlencode({"session_dir": str(slot)}))
            check(view["source"]["session_id"] == sid and view["conversation"]["messages"] == [],
                  "ordinary empty sibling UUID or contents changed")
            response = request(port, token, "/shutdown", {"id":"e2d10-shutdown"})
            check(response.get("ok") is True and proc.wait(timeout=8) == 0 and len(ready()) == 1,
                  "unclean shutdown")
            return {"mode": mode, "ready_records": 1, "bootstrap_path_and_workspace": True,
                    "durable_uuid": True, "empty_history": True, "clean_shutdown": True}
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait(timeout=5)


def run_backend(root, backend, core, reference):
    case = json.loads((root / backend / "case.json").read_text())
    toys = root / backend / "producer/tmp"
    work = owned(case["init"]["workspace"], toys)
    config = owned(case["init"]["config_root"], toys)
    path = owned(case["init"]["profile"]["path"], config, False)
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == case["init"]["profile"]["file_sha256"], "fixture profile changed")
    base_cfg = json.loads(raw)
    sid = case["sibling"]["session"]["session_id"]
    check(str(uuid.UUID(sid)) == sid and sid != case["retired"]["session"]["session_id"], "bad synthetic identity")
    slot = owned(case["sibling"]["session_dir"], config / "sessions")
    key = json.loads(case["sibling"]["session"]["key"])
    check(key["path"] == str(slot) and key["workspace"] == str(work) and key["parent_session_id"] is None
          and re.fullmatch(r"\d{10}",slot.name), "not independently created ordinary root")
    stock = base_cfg["components"]["stock-e2b-fixture"]
    checked_elf(stock["command"], STORAGE_SHA)
    owned(stock["cwd"], root / backend)
    check(base_cfg["modules"] == {"session_storage":backend} and len(base_cfg["components"]) == 1
          and base_cfg["tools"]["enabled"] == [], "not the pinned synthetic storage-only profile")
    if reference is not None:
        base_cfg["components"]["test-model"] = {"command":str(reference),"exports":{"model":{"fake":{}}}}
        base_cfg["module_config"] = {"model":{"fake":{"implementation":"fake","stream_delay_ms":1}}}
    with tempfile.TemporaryDirectory(prefix="e2d10-",dir=root/backend) as tmp:
        # AppConfig uses the directory containing the profile as its storage root.
        # Leave the producer's pinned original profile bytes untouched.
        with tempfile.NamedTemporaryFile(dir=config, suffix=".json", mode="w") as augmented:
            json.dump(base_cfg, augmented)
            augmented.flush()
            cfg = path if reference is None else Path(augmented.name)
            return [launch(core,cfg,work,slot,sid,Path(tmp),mode)
                    for mode in ("exact","wrong-id","absent","legacy")]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fixture-root", type=Path, required=True)
    ap.add_argument("--core-elf", type=Path, required=True)
    ap.add_argument("--core-sha256", required=True)
    ap.add_argument("--reference-elf", type=Path)
    ap.add_argument("--backend", choices=["jsonl","sqlite","both"], default="both")
    args = ap.parse_args()
    os.umask(0o077)
    root = owned(args.fixture_root, Path("/tmp"))
    check(root.parent == Path("/tmp") and root.name.startswith("e2d6-matched-read-")
          and not root.stat().st_mode & 0o077, "need dedicated private E2d6 fixture, not user data")
    manifest = json.loads((root / "summary.json").read_text())
    check(manifest["producer_sha256"] == PRODUCER_SHA and manifest["worker_sha256"] == STORAGE_SHA,
          "unrecognized fixture producer")
    core = checked_elf(args.core_elf,args.core_sha256)
    ref = checked_elf(args.reference_elf,REF_SHA) if args.reference_elf else None
    backends = ("jsonl","sqlite") if args.backend == "both" else (args.backend,)
    outcome = {b: run_backend(root,b,core,ref) for b in backends}
    print(json.dumps({"scope":"ordinary unconverted saved HTTP startup; no chat turn or migration cutover",
                      "core_sha256":args.core_sha256,"worker_sha256":STORAGE_SHA,
                      "reference_sha256":REF_SHA if ref else None,"cases":outcome},ensure_ascii=False))


if __name__ == "__main__":
    main()
