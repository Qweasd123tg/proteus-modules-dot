"""Fixed synthetic P5 observer subscription parity; prebuilt, pinned-only."""
import argparse
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import select
import shlex
import shutil
import subprocess
import time
import tomllib
from urllib.parse import urlencode, urlsplit

TREE = "c67c5f8010688253f1b3a6f465aa3d97153e000d"
COMMIT = "058bf7ffea5f9e2a661028f47318dd9da84c7d3b"
PINS = {
    "core": "2ea6d7367e26ae8412d4b4473e66bf33c1b3ba2a704096573a2033760cbd0415",
    "reference": "1ae9af35977b10c6e132da9bf6fedde13b69088b15a8406f87f3298a4cba2b4c",
    "storage": "c66ad69ff2fc72712f609109e586f006872d5f46cbe20ec3fae00faaaa9c2a3d",
    "node": "acbe4b8d9153b841ed0697cbfc4f93e767386620edb745ab9358306c0a6f31aa",
    "observer": "1b69d6639e8dbcecc95a9fbe8b3f9dd7baac34a15f3bfe45c65e28d4d79de091",
}
SDK_PINS = {
    "worker.mjs": "731299aafcb7cf2745c1d77e0da6287b2a3a79d612df3d572e32c33b84a4d4c2",
    "hooks.mjs": "692a956bd033d69d83bf40eb855ef6cc6406b3d831db58edc44fb4de0d69c94f",
    "validation.mjs": "14dd7139012f84140edff1804c2d5325d0b0c0168471c7a3d9e221b141e4149c",
}
PROFILE_PIN = "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9"
NAME = "sample.settled"
PROMPT = "ordinary synthetic greeting"

def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()

def pin(path, expected):
    with path.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != expected:
        raise RuntimeError(f"pin mismatch for {path.name}: {actual}")

def preflight(path):
    if any(shutil.disk_usage(d).free <= 2**31 for d in (path, "/tmp")):
        raise RuntimeError("insufficient working or temporary space")

@contextmanager
def server(root, core, profile, label):
    preflight(root)
    token = secrets.token_hex(24)
    env = {key: str(root) for key in ("HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME",
            "XDG_CACHE_HOME", "XDG_DATA_HOME", "TMPDIR", "PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC", NODE_DISABLE_COMPILE_CACHE="1")
    cmd = [str(core), "--config", str(profile), "--cwd", str(root), "--new-session",
           "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    with (root / (label + "-stderr.log")).open("wb") as stderr, subprocess.Popen(
        cmd, cwd=root, env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=stderr,
    ) as proc:
        try:
            assert select.select([proc.stdout], [], [], 12)[0], "readiness deadline"
            ready = json.loads(proc.stdout.readline())
            addr = urlsplit(ready["origin"])
            assert ready["type"] == "http_ready" and addr.hostname == "127.0.0.1"

            def request(method, path, body=None):
                con = http.client.HTTPConnection("127.0.0.1", addr.port, timeout=10)
                try:
                    con.request(method, path, body=None if body is None else json.dumps(body),
                            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
                    response = con.getresponse()
                    data = response.read(2**20)
                    assert response.status == 200, (method, path.split("?")[0], response.status)
                    return json.loads(data)
                finally:
                    con.close()

            yield request
            assert request("POST", "/request", {"type": "shutdown", "id": "stop"})["ok"]
            assert proc.wait(timeout=8) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

def markers(path):
    return [line for line in path.read_text().splitlines()
            if line.startswith("settled-observer: ")] if path.exists() else []

def case(root, sdk, args, subscription, expected):
    root.mkdir(mode=0o700)
    entry = root / "settled.mjs"
    shutil.copyfile(args.observer, entry)
    pin(entry, PINS["observer"])
    log = root / "observer.log"
    launcher = root / "observe"
    launcher.write_text("#!/bin/sh\nexec " + shlex.join([str(args.node), str(sdk / "worker.mjs")]) +
                        " 2>>" + shlex.quote(str(log)) + "\n")
    launcher.chmod(0o700)
    profile = root / "profile.json"
    cfg = tomllib.loads(args.template.read_text())
    # Do not read human-machine instructions or invoke any optional tools.
    cfg.pop("instructions")
    cfg["tools"]["enabled"] = []
    cfg["components"]["reference-agent"]["command"] = str(args.reference)
    cfg["components"]["session-storage"]["command"] = str(args.storage)
    cfg["modules"]["hooks"] = [NAME]
    cfg["components"]["reference-agent"]["exports"].pop("hook")
    cfg["module_config"]["hook"] = {}
    if subscription is not None:
        cfg["modules"]["hook_events"] = {NAME: subscription}
    cfg["components"]["sample-observer"] = {"command": str(launcher), "exports": {"hook": {NAME: {}}}}
    cfg["module_config"]["hook"][NAME] = {"entry": str(entry)}
    profile.write_text(json.dumps(cfg))

    with server(root, args.core, profile, "live") as ask:
        new = ask("POST", "/new-session", {"id": "new"})
        assert new["ok"]
        session = Path(new["output"]["session_dir"]).resolve()
        assert session.is_relative_to(root) and session != root
        address = "?" + urlencode({"session_dir": str(session)})
        journal = session / "journal.jsonl"
        assert not journal.exists()
        ack = ask("POST", "/send-async", {"id": "turn", "session_dir": str(session), "text": PROMPT})
        assert ack["ok"] and ack["output"]["accepted"] and ack["output"]["run_id"] == "turn"
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            rows = []
            if journal.is_file():
                try:
                    rows = [json.loads(line) for line in journal.read_bytes().splitlines()]
                except json.JSONDecodeError:
                    pass
            if any(row["kind"] == "turn_settled" for row in rows):
                break
            time.sleep(0.025)
        else:
            raise RuntimeError("settlement deadline")
        history = ask("GET", "/history" + address)
        conversation = ask("GET", "/conversation" + address)["conversation"]

    data = journal.read_bytes()
    rows = [json.loads(line) for line in data.splitlines()]
    settled, = (row for row in rows if row["kind"] == "turn_settled")
    outcome = settled["payload"]["value"]
    assert outcome["status"] == "success" and outcome["output"]["text"].startswith("Fake final answer.")
    messages = [(m["role"], m["text"]) for m in history]
    assert messages == [("user", PROMPT), ("assistant", outcome["output"]["text"])]
    assert "tools=0" in messages[-1][1]
    traces = []
    settled_records = 0
    for row in rows:
        if row["kind"] != "hook_invoked":
            continue
        value = row["payload"]["value"]
        trace = value.get("trace", value)
        if trace["input"]["event"]["event"] != "turn_settled":
            continue
        settled_records += 1
        for step in trace["steps"]:
            if step["module_id"] == NAME:
                assert step["outcome"]["status"] == "accepted"
                traces.append(row["turn_id"])
    assert markers(log) == ["settled-observer: success"] * expected
    assert settled_records == expected
    assert traces == [settled["turn_id"]] * expected
    kinds = [row["kind"] for row in rows]
    assert kinds.count("model_request_recorded") == kinds.count("model_response_recorded") == 1
    assert not any(kind.startswith("tool_") for kind in kinds)

    with server(root, args.core, profile, "cold") as ask:
        cold = ask("GET", "/history" + address)
        assert [(row["role"], row["text"]) for row in cold] == messages, "cold visible history changed"
        cold_conversation = ask("GET", "/conversation" + address)["conversation"]
        assert conversation["messages"] == cold_conversation["messages"], "cold canonical messages changed"
        assert conversation["revision"] == cold_conversation["revision"], "cold canonical revision changed"
    assert journal.read_bytes() == data, "cold history read changed journal bytes"
    assert markers(log) == ["settled-observer: success"] * expected, "cold read triggered observer"
    return {"subscription": subscription, "settled_records": settled_records,
            "settled_steps": len(traces), "local_fake_model_requests": 1, "tool_records": 0,
            "success_diagnostics": len(markers(log)), "successful_turns": 1,
            "visible_messages": len(messages), "cold_visible_roles_text_equal": True, "cold_canonical_messages_and_revision_equal": True,
            "cold_journal_bytes_unchanged": True}, messages

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*PINS, "core-source", "core-receipt", "scratch"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    if not __debug__ or args.scratch.exists() or args.scratch.is_symlink():
        parser.error("enable assertions and name a new directory")
    args.scratch = args.scratch.resolve()
    preflight(args.scratch.parent)
    for name, expected in PINS.items():
        path = getattr(args, name).resolve(strict=True)
        pin(path, expected)
        setattr(args, name, path)
    receipt = json.loads(args.core_receipt.read_text())
    assert receipt == {"tree": TREE, "core_commit": COMMIT, "elf_sha256": PINS["core"]}
    args.template = args.core_source.resolve() / "examples/configs/proteus.one-component.example.toml"
    pin(args.template, PROFILE_PIN)
    args.scratch.mkdir(mode=0o700)
    sdk = args.scratch / "sdk"
    sdk.mkdir(mode=0o700)
    for name, expected in SDK_PINS.items():
        src = args.core_source.resolve() / "examples/modules/hook-process" / name
        pin(src, expected)
        dest = sdk / name
        shutil.copyfile(src, dest)
        pin(dest, expected)
    results, outputs = {}, []
    for name, subscription, expected in (("wildcard", None, 1), ("empty", [], 0),
                                         ("settled-only", ["turn_settled"], 1)):
        results[name], output = case(args.scratch / name, sdk, args, subscription, expected)
        outputs.append(output)
    assert all(output == outputs[0] for output in outputs)
    print(json.dumps({"core_receipt": receipt, "artifact_sha256": PINS,
                      "sdk_sha256": SDK_PINS, "template_sha256": PROFILE_PIN,
                      "cases": results, "all_visible_outputs_equal": True}, indent=2))

if __name__ == "__main__":
    main()
