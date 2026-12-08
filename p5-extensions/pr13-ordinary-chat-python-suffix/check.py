"""P5 native headless: shipped Python compactor and normal chat workflow."""
import argparse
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
}
PROMPTS = ("P5 ordinary first turn", "P5 ordinary retained turn", "P5 ordinary third turn")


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
                    assert response.status == 200, (label, method, path, response.status, data[:1000])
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


def profile_file(root, pins, sources, enabled):
    defaults, compactor, helper = SOURCES
    profile = tomllib.loads(sources[defaults].decode())
    profile.pop("instructions", None)
    profile["tools"]["enabled"] = []
    profile["modules"]["hooks"] = ["python_suffix"]
    profile["modules"]["hook_events"] = {"python_suffix": ["before_context"] if enabled else []}
    profile["module_config"]["hook"] = {
        "python_suffix": {"trigger_messages": 3, "retain_user_turns": 1},
    }
    worker = root / "context-preparation-process" / "prepare.py"
    worker.parent.mkdir(mode=0o700)
    worker.write_bytes(sources[compactor])
    (root / "component_runtime.py").write_bytes(sources[helper])
    profile["components"]["python-compactor"] = {
        "command": "/usr/bin/python3", "args": ["-B", str(worker)], "exports": {"hook": {"python_suffix": {}}},
    }
    profile["components"]["reference-agent"]["command"] = str(pins["reference"])
    profile["components"]["session-storage"]["command"] = str(pins["storage"])
    path = root / "profile.json"
    path.write_text(json.dumps(profile))
    return path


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


def exercise(root, pins, sources, enabled):
    root.mkdir(mode=0o700)
    profile = profile_file(root, pins, sources, enabled)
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
            out = ask("POST", "/request" + query, {"type": "send", "id": f"turn-{i}", "text": prompt})
            assert out["ok"] and out["output"]["text"].startswith("Fake final answer."), out
            if i == 2:
                seed_view = read_chat(ask, query)
                assert len(seed_view) == 4 and [r["text"] for r in seed_view[::2]] == list(PROMPTS[:2])
                before = journal.read_bytes()
        live = read_chat(ask, query)
        assert len(live) == 6 and live[:4] == seed_view
        assert [r["text"] for r in live if r["role"] == "user"] == list(PROMPTS)
        after_send = journal.read_bytes()
        assert len(after_send) > len(before) and after_send.startswith(before)
    disk_floor(root)
    assert journal.read_bytes() == after_send
    rows = journal_rows(after_send)
    turns = [row for row in rows if row["kind"] == "turn_settled"]
    assert len(turns) == 3 and all(payload(row)["status"] == "success" for row in turns)
    ids = [row["turn_id"] for row in turns]
    assert len(set(ids)) == 3
    assert not [row for row in rows if row["kind"].startswith("tool_")]
    requests = [row for row in rows if row["kind"] == "model_request_recorded"]
    assert [row["turn_id"] for row in requests] == ids, requests
    responses = [row for row in rows if row["kind"] == "model_response_recorded"]
    assert [row["turn_id"] for row in responses] == ids
    assert all(payload(row)["origin"] == "direct" for row in requests), requests
    last = requests[-1]
    current_view = [r for r in live if r["text"] == PROMPTS[2] and r["role"] == "user"]
    assert len(current_view) == 1
    seed_ids = [r["message_id"] for r in seed_view]
    final_model_ids = [m["id"] for m in payload(last)["request"]["messages"]]
    active_ids = seed_ids[2:] if enabled else seed_ids
    assert [mid for mid in final_model_ids if mid in seed_ids] == active_ids
    assert final_model_ids.count(current_view[0]["message_id"]) == 1
    projections = [r for r in rows if suffixed(r)]
    assert projections == [row for row in rows if row["kind"] == "history_mutated"
                           and payload(row).get("compaction")]
    assert len(projections) == int(enabled)
    checkpoint_counts = None
    if enabled:
        changed, = projections
        assert changed["turn_id"] == ids[-1]
        step_rows = [r for r in rows if r["kind"] == "hook_invoked" and r["turn_id"] == ids[-1]]
        before_context = []
        for r in step_rows:
            trace = payload(r)
            trace = trace.get("trace", trace)
            if trace["input"]["event"]["event"] == "before_context":
                before_context.append((r, trace))
        (hook, trace), = before_context
        step, = trace["steps"]
        assert step["module_id"] == "python_suffix" and step["outcome"]["status"] == "accepted"
        observed = step["outcome"]["response"]["output"]
        assert observed["changed"] and [m["id"] for m in observed["messages"]] == active_ids
        assert trace["input"]["event"]["input"]["reason"] == "codex_pre_turn"
        checkpoint, = projections
        cp = payload(checkpoint)
        assert cp["messages"][:len(active_ids)] == observed["messages"]
        assert [m["id"] for m in cp["messages"]] == active_ids + [current_view[0]["message_id"]]
        assert hook["session_seq"] < checkpoint["session_seq"] < last["session_seq"]
        checkpoint_counts = [cp["compaction"]["input_messages"], cp["compaction"]["output_messages"]]
        assert checkpoint_counts == [4, 2]
    else:
        assert not [row for row in rows if row["kind"] == "hook_invoked"]

    with instance(root, pins["cli"], profile, "fresh", resume=session) as (ask, fresh_pid):
        assert fresh_pid != live_pid
        cold = read_chat(ask, query)
        assert cold == live
        analysis = ask("GET", "/analysis" + query)["selected"]
        assert analysis["turn_id"] == ids[-1] and analysis["error"] is None
        assert journal.read_bytes() == after_send
    assert journal.read_bytes() == after_send
    return {
        "subscription": ["before_context"] if enabled else [],
        "ordinary_successful_turns": len(turns),
        "direct_local_fake_model_requests": len(requests),
        "compaction_checkpoint_count": len(projections),
        "checkpoint_input_output": checkpoint_counts,
        "previous_history_ids_in_third_model_request": len(active_ids),
        "visible_history_messages": len(live),
        "original_visible_history_identity_preserved": True,
        "visible_user_turns_from_fixture": [PROMPTS.index(r["text"]) + 1 for r in live if r["role"] == "user"],
        "old_journal_prefix_byte_identical": True,
        "cold_read_same_output_same_bytes": True,
    }


def main():
    root, pins, sources = inputs()
    cases = [exercise(root / name, pins, sources, enabled)
             for name, enabled in [("off", False), ("on", True)]]
    print(json.dumps({"tree": TREE, "core": CORE, "pins": PINS, "source_pins": SOURCES,
                      "workflow": "coding.codex_loop", "model": "fake", "tools": [],
                      "session_storage": "jsonl", "cases": cases}, indent=2))


if __name__ == "__main__":
    main()
