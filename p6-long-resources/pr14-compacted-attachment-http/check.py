"""Retrieve a normal chat attachment after compaction and a clean Core restart."""
import argparse
import base64
from contextlib import closing, contextmanager
import hashlib
import http.client
import json
from pathlib import Path
import secrets
import select
import shutil
import subprocess
import tomllib
import urllib.parse

TREE = "c67c5f8010688253f1b3a6f465aa3d97153e000d"
CORE = "058bf7ffea5f9e2a661028f47318dd9da84c7d3b"
PINS = {
    "cli": "2ea6d7367e26ae8412d4b4473e66bf33c1b3ba2a704096573a2033760cbd0415",
    "reference": "1ae9af35977b10c6e132da9bf6fedde13b69088b15a8406f87f3298a4cba2b4c",
    "storage": "c66ad69ff2fc72712f609109e586f006872d5f46cbe20ec3fae00faaaa9c2a3d",
}
SOURCES = {
    "examples/configs/proteus.one-component.example.toml":
        "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9",
    "examples/modules/context-preparation-process/prepare.py":
        "a065112ddd28e65fad64c8714de8a9c014a92ba3cee43eb53aecf98c378e40c7",
    "examples/modules/component_runtime.py":
        "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
    "crates/proteus-core/tests/fixtures/process_model.py":
        "2519f272ced17babb3e5e01575fae46ef9af232381ad4e7f0df7952270f1cb0e",
}
PROMPTS = ("First synthetic tile.", "Plain second turn.", "Plain third turn.")
ATTACHMENT = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c49444154789c6310f25f000001780102507f0b1d0000000049454e44ae426082")
ATTACHMENT_NAME = "one.png"
ATTACHMENT_ID = "08338367af49922a97de4584f4f58db9ee208e80a8fdac3a5bad7574ff2860c7"


def hash_file(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def disk_floor(path):
    assert shutil.disk_usage(path).free > (2 << 30)
    assert shutil.disk_usage("/tmp").free > (2 << 30)


def inputs():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (*PINS, "core-source", "build-receipt", "scratch"):
        parser.add_argument("--" + flag, required=True, type=Path)
    options = parser.parse_args()
    root = options.scratch.parent.resolve(strict=True) / options.scratch.name
    assert not root.exists() and not root.is_symlink()
    disk_floor(root.parent)
    receipt = json.loads(options.build_receipt.read_bytes())
    assert (receipt["tree"], receipt["core_commit"], receipt["elf_sha256"]) == (
        TREE, CORE, PINS["cli"])
    pins = {name: getattr(options, name).resolve(strict=True) for name in PINS}
    for name, path in pins.items():
        assert hash_file(path) == PINS[name], name
    src = {}
    for path, expected in SOURCES.items():
        data = subprocess.check_output(
            ["git", "-C", str(options.core_source.resolve(strict=True)), "show", f"{TREE}:{path}"],
            timeout=10,
        )
        assert hashlib.sha256(data).hexdigest() == expected, path
        src[path] = data
    root.mkdir(mode=0o700)
    return root, pins, src


@contextmanager
def instance(root, cli, profile, label, resume=None):
    disk_floor(root)
    token = secrets.token_hex(24)
    env = {key: str(root) for key in (
        "HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
        "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME",
    )}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC")
    # Fresh HTTP process for the read: query addresses the saved chat directly,
    # with no new send, /resume migration or synthetic model callback.
    selector = ["--resume-session", str(resume)] if resume else ["--new-session"]
    command = [str(cli), "--config", str(profile), "--cwd", str(root), *selector,
               "server", "http", "--host", "127.0.0.1", "--port", "0",
               "--token", token, "--ready-stdout"]
    with (root / f"{label}-stderr.log").open("wb") as err, subprocess.Popen(
        command, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err,
    ) as proc:
        try:
            assert select.select([proc.stdout], [], [], 15)[0], ("no HTTP readiness", label)
            first = proc.stdout.readline()
            assert first, ("process closed before HTTP ready", label, (root / f"{label}-stderr.log").read_text())
            ready = json.loads(first)
            origin = urllib.parse.urlsplit(ready["origin"])
            assert ready["type"] == "http_ready" and origin.hostname == "127.0.0.1"

            def ask(method, path, body=None):
                with closing(http.client.HTTPConnection(origin.hostname, origin.port, timeout=15)) as conn:
                    conn.request(method, path, body=None if body is None else json.dumps(body),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {token}"})
                    response = conn.getresponse()
                    data = response.read(2 << 20)
                    mime = response.getheader("Content-Type", "").split(";")[0]
                    assert response.status == 200, (label, method, path, response.status, data[:1000])
                if path.startswith("/image?"):
                    assert mime == "image/png", mime
                    return data
                assert mime == "application/json", mime
                return json.loads(data)

            yield ask, proc.pid
            stop = ask("POST", "/request", {"type": "shutdown", "id": "stop"})
            assert stop["ok"] and proc.wait(timeout=10) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def profile_file(root, pins, sources):
    defaults, compactor, helper, model = SOURCES
    profile = tomllib.loads(sources[defaults].decode())
    profile.pop("instructions", None)
    profile["tools"]["enabled"] = []
    profile["active_provider"] = "vision"
    profile["providers"] = {
        "vision": {"provider": "vision", "model": "fixture", "stream": True},
    }
    profile["modules"] = {
        "workflow": "coding.codex_loop", "policy": "allow_all", "session_storage": "jsonl",
        "hooks": ["python_suffix"], "hook_events": {"python_suffix": ["before_context"]},
    }

    model_rel = Path(model)
    for rel, data in ((Path(helper), sources[helper]),
                      (Path(compactor), sources[compactor]), (model_rel, sources[model])):
        target = root / rel
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_bytes(data)
    storage = profile["components"]["session-storage"]
    storage["command"] = str(pins["storage"])
    profile["components"] = {
        "session-storage": storage,
        "workflow": {"command": str(pins["reference"]), "exports": {
            "workflow": {"coding.codex_loop": {}}, "policy": {"allow_all": {}},
        }},
        "python-compactor": {
            "command": "/usr/bin/python3", "args": ["-B", str(root / compactor)],
            "exports": {"hook": {"python_suffix": {}}},
        },
        "vision": {
            "command": "/usr/bin/python3", "args": ["-B", str(root / model_rel)],
            "exports": {"model": {"vision": {}}},
        },
    }
    supports = ("tools", "system_role", "developer_role", "streaming", "image_input",
                "file_input", "json_schema", "cache_hints", "freeform_tools", "reasoning_config",
                "parallel_tool_calls", "compaction")
    caps = {
        f"supports_{key}": key in ("tools", "system_role", "developer_role", "streaming", "image_input")
        for key in supports
    }
    caps.update(provider_hosted_tools=[], max_input_tokens=16000, max_output_tokens=2048)
    output = {
        "id": "e1cd8508-cac3-42cb-b190-4cbb74bd1f8f", "role": "Assistant",
        "phase": None, "name": None, "tool_call_id": None, "metadata": None,
        "parts": [{
            "part_id": "a76ebebf-f212-415a-b0dc-b51cb0185886", "provenance": "model",
            "scope": "conversation", "payload": {"Text": {"text": "fixture"}},
        }],
    }
    capture = root / "model-requests.jsonl"
    profile["module_config"] = {
        "model": {"vision": {
            "descriptor": {"adapter_id": "vision-probe", "capabilities": caps, "hosted_tools": []},
            "mode": "image_probe", "capture_path": str(capture), "terminal": {
                "kind": "response", "response": {
                    "messages": [output], "tool_calls": [], "finish_reason": "Stop",
                    "end_turn": None, "usage": None, "provider_metadata": None,
                },
            },
        }},
        "hook": {"python_suffix": {"trigger_messages": 3, "retain_user_turns": 1}},
    }
    path = root / "profile.json"
    path.write_text(json.dumps(profile))
    return path, capture


def read_chat(ask, query):
    return [row for row in ask("GET", "/history" + query) if row["role"] in ("user", "assistant")]


def journal_rows(data):
    return [json.loads(line) for line in data.splitlines()]


def payload(row):
    return row["payload"]["value"]


def suffixed(row):
    return row["kind"] == "history_mutated" and payload(row).get("mutation") == "checkpoint" and (
        (payload(row).get("compaction") or {}).get("summary_source") == "deterministic_suffix"
    )


def image_ids(messages):
    return [part["payload"]["Image"]["image"]["id"]
            for message in messages for part in message["parts"] if "Image" in part["payload"]]


def verify_attachment(ask, query, session, view):
    assert [row["role"] for row in view] == ["user", "assistant"] * 3
    assert [row["text"] for row in view[::2]] == list(PROMPTS)
    for row in view[1:]:
        assert row["images"] == []
    ref, = view[0]["images"]
    assert view[0]["message_id"]
    assert (ref["id"], ref["name"], ref["mime_type"]) == (
        ATTACHMENT_ID, ATTACHMENT_NAME, "image/png")
    uri = "/image?" + urllib.parse.urlencode({"session_dir": str(session), "path": ref["id"]})
    assert ask("GET", uri) == ATTACHMENT


def main():
    root, pins, sources = inputs()
    assert len(ATTACHMENT) == 69 and hashlib.sha256(ATTACHMENT).hexdigest() == ATTACHMENT_ID
    profile, capture = profile_file(root, pins, sources)
    with instance(root, pins["cli"], profile, "live") as (ask, live_pid):
        bootstrap = ask("GET", "/bootstrap")
        session = bootstrap.get("session_dir")
        if session is None:
            new = ask("POST", "/new-session", {"id": "new"})
            assert new["ok"], new
            session = new["output"]["session_dir"]
        session = Path(session)
        assert session.is_absolute() and session.resolve().is_relative_to(root)
        journal = session / "journal.jsonl"
        query = "?" + urllib.parse.urlencode({"session_dir": str(session)})
        for i, prompt in enumerate(PROMPTS, 1):
            body = {"session_dir": str(session), "id": f"turn-{i}", "text": prompt}
            if i == 1:
                body["images"] = [{
                    "name": ATTACHMENT_NAME, "mime_type": "image/png",
                    "data": base64.b64encode(ATTACHMENT).decode("ascii"),
                }]
            out = ask("POST", "/send", body)
            assert out["ok"] and out["output"]["text"] == f"Images received: {int(i < 3)}", out
            if i == 2:
                seed_view = read_chat(ask, query)
                assert len(seed_view) == 4 and [r["text"] for r in seed_view[::2]] == list(PROMPTS[:2])
                before = journal.read_bytes()
        after_send = journal.read_bytes()
        assert len(after_send) > len(before) and after_send.startswith(before)
        live = read_chat(ask, query)
        assert live[:4] == seed_view
        verify_attachment(ask, query, session, live)
        assert journal.read_bytes() == after_send
    assert journal.read_bytes() == after_send

    rows = journal_rows(after_send)
    turns = [row for row in rows if row["kind"] == "turn_settled"]
    assert len(turns) == 3 and all(payload(row)["status"] == "success" for row in turns)
    ids = [row["turn_id"] for row in turns]
    assert len(set(ids)) == 3
    assert not [row for row in rows if row["kind"].startswith("tool_")]
    requests = [row for row in rows if row["kind"] == "model_request_recorded"]
    assert [row["turn_id"] for row in requests] == ids
    assert all(payload(row)["origin"] == "direct" for row in requests)
    expected = [[ATTACHMENT_ID], [ATTACHMENT_ID], []]
    assert [image_ids(payload(row)["request"]["messages"]) for row in requests] == expected
    captured = capture.read_bytes()
    assert [image_ids(req["messages"]) for req in journal_rows(captured)] == expected
    checkpoint, = [row for row in rows if row["kind"] == "history_mutated"
                   and payload(row).get("compaction")]
    assert suffixed(checkpoint)
    assert checkpoint["turn_id"] == ids[-1] and checkpoint["session_seq"] < requests[-1]["session_seq"]
    cp = payload(checkpoint)
    assert (cp["compaction"]["input_messages"], cp["compaction"]["output_messages"]) == (4, 2)
    assert [m["id"] for m in cp["messages"]] == [r["message_id"] for r in live[2:5]]
    assert image_ids(cp["messages"]) == []
    assert any(row["kind"] == "history_mutated" and row["turn_id"] == ids[0]
               and any(message["id"] == live[0]["message_id"] and image_ids([message]) == [ATTACHMENT_ID]
                       for message in payload(row)["messages"])
               for row in journal_rows(before)), "original attachment in unchanged journal prefix"

    with instance(root, pins["cli"], profile, "fresh", resume=session) as (ask, fresh_pid):
        assert fresh_pid != live_pid
        cold = read_chat(ask, query)
        assert cold == live
        verify_attachment(ask, query, session, cold)
        assert journal.read_bytes() == after_send and capture.read_bytes() == captured
    assert journal.read_bytes() == after_send and capture.read_bytes() == captured
    result = {
        "tree": TREE, "core": CORE, "pins": PINS, "source_pins": SOURCES,
        "workflow": "coding.codex_loop", "model": "local image_probe", "tools": [],
        "session_storage": "jsonl", "ordinary_successful_turns": 3,
        "model_image_counts": [len(ids) for ids in expected],
        "compaction_checkpoint_input_output": [4, 2],
        "png_bytes": len(ATTACHMENT), "png_sha256": ATTACHMENT_ID, "mime": "image/png",
        "visible_history_messages": len(live),
        "clean_core_exits": 2, "same_visible_ref_and_image_bytes_after_restart": True,
        "old_journal_prefix_byte_identical": True, "reads_did_not_write_journal_or_call_model": True,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
