#!/usr/bin/env python3
"""Separate candidate-only ordinary saved-text smoke; no migrated selection."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import runpy
import secrets
import subprocess
import tempfile
import time
from urllib.parse import urlencode
import uuid

base = runpy.run_path(str(Path(__file__).resolve().with_name("product_smoke.py")))
pinned_elf = base["pinned_elf"]
require = base["require"]
capture = base["capture"]
request = base["request"]
directory = base["directory"]
bare_env = base["bare_env"]
ready_port = base["ready_port"]
write_profile = base["write_profile"]
reap_on_error = base["reap_on_error"]
TEXT = "Say hello in this synthetic Proteus test."


@contextmanager
def launch(core, profile, work, root, env, resume=None):
    token = secrets.token_hex(32)
    selector = [] if resume is None else ["--resume-session", resume]
    cmd = [core, "--config", profile, "--cwd", work, *selector, "server", "http",
           "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    with tempfile.TemporaryFile(dir=root) as out, tempfile.TemporaryFile(dir=root) as err:
        child = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        try:
            end = time.monotonic() + 20
            while (port := ready_port(capture(out))) is None:
                if child.poll() is not None or time.monotonic() > end:
                    diag = capture(err)[-1800:].replace(token, "<test-http-token>")
                    raise RuntimeError(f"ordinary HTTP did not become ready (exit {child.returncode}): {diag}")
                time.sleep(0.02)
            yield port, token, child.pid
            response = request(port, token, "/shutdown", {"id": "e2d36-saved-shutdown"})
            require(response.get("ok") is True and child.wait(timeout=8) == 0
                    and ready_port(capture(out)) == port, "unclean ordinary shutdown")
        finally:
            reap_on_error(child)


def run_case(root, core, storage, reference, backend):
    work = directory(root / "workspace")
    env = bare_env(root)
    conf = directory(root / "config") / "profile.json"
    write_profile(conf, work, storage, reference, backend)
    config = json.loads(conf.read_text())
    config["modules"].update(workflow="coding.single_loop", context="simple", policy="allow_all")
    config["components"]["e2d36-local-reference"]["exports"].update(
        workflow={"coding.single_loop": {}}, context={"simple": {}}, policy={"allow_all": {}},
    )
    conf.write_text(json.dumps(config))
    before_config = conf.read_bytes()
    with launch(core, conf, work, root, env) as (port, token, pid1):
        boot = request(port, token, "/bootstrap")
        slot = Path(boot["session_dir"])
        require(boot["cwd"] == str(work) and slot.is_relative_to(conf.parent / "sessions")
                and slot.resolve() == slot and not slot.exists(), "not an isolated fresh chat")
        sent = request(port, token, "/send", {"id": "e2d36-saved-text", "text": TEXT, "session_dir": str(slot)})
        require(sent.get("ok") is True, f"ordinary fake /send failed: {sent}")
        path = "/conversation?" + urlencode({"session_dir": str(slot)})
        current = request(port, token, path)
        history = current["conversation"]["messages"]
        sid = current["source"]["session_id"]
        require(str(uuid.UUID(sid)) == sid and uuid.UUID(sid).int != 0, "bad durable UUID")
        require(slot.is_dir() and len(history) == 2 and [m["role"] for m in history] == ["User", "Assistant"]
                and all(len(m["parts"]) == 1 for m in history), "wrong settled synthetic turn shape")
        user, assistant = (m["parts"][0]["payload"]["Text"]["text"] for m in history)
        require(user == TEXT and assistant.startswith("Fake final answer.") and "tools=0" in assistant,
                "wrong settled text or unexpected tool involvement")
    first = slot.stat()
    with launch(core, conf, work, root, env, slot) as (port, token, pid2):
        boot = request(port, token, "/bootstrap")
        then = request(port, token, path)
        after = slot.stat()
        require(pid1 != pid2 and boot["session_dir"] == str(slot) and boot["cwd"] == str(work)
                and (first.st_dev, first.st_ino) == (after.st_dev, after.st_ino)
                and then["source"]["session_id"] == sid and then["conversation"]["messages"] == history,
                "fresh process changed saved identity or exact settled history without another send")
    require(conf.read_bytes() == before_config, "synthetic configuration mutated")
    return {"sequential_clean_core_launches": 2, "ordinary_text_turns": 1, "messages_on_both": 2,
            "exact_history_and_uuid_equal": True, "same_directory_inode": True, "profile_unchanged": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--core-sha256", required=True)
    p.add_argument("--storage", type=Path, required=True)
    p.add_argument("--storage-sha256", required=True)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--reference-sha256", default=base["REFERENCE_SHA"])
    a = p.parse_args()
    os.umask(0o077)
    core = pinned_elf(a.core, a.core_sha256)
    storage = pinned_elf(a.storage, a.storage_sha256)
    reference = pinned_elf(a.reference, a.reference_sha256)
    with tempfile.TemporaryDirectory(prefix="proteus-e2d36-turn-", dir="/tmp") as tmp:
        root = Path(tmp)
        cases = {b: run_case(directory(root / b), core, storage, reference, b) for b in ("jsonl", "sqlite")}
        print(json.dumps({"scope": "normal synthetic text, real CLI and loopback, unconverted JSONL/SQLite only",
                          "core_sha256": a.core_sha256, "storage_sha256": a.storage_sha256,
                          "reference_sha256": a.reference_sha256, "cases": cases}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
