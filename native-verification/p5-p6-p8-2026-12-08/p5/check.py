"""Exact native Core: public BeforeContext checkpoint compaction across a fresh process."""
import argparse
from copy import deepcopy
import time
import uuid
from contextlib import contextmanager
import hashlib
import http.client
import json
from pathlib import Path
import secrets
import select
import shutil
import subprocess
import urllib.parse

HERE = Path(__file__).resolve().parent
TREE = "8b368eaf93f840744e3a3bc524c5cd3decacd1a1"
UPSTREAM_BASE = "058bf7ffea5f9e2a661028f47318dd9da84c7d3b"
PINS = {
    "cli": "17ee86d425285ff21da14c7bf19c04d9c028c32fb070b78489b6b0df0efd080a",
    "node": "acbe4b8d9153b841ed0697cbfc4f93e767386620edb745ab9358306c0a6f31aa",
    "reference": "1ae9af35977b10c6e132da9bf6fedde13b69088b15a8406f87f3298a4cba2b4c",
    "storage": "c66ad69ff2fc72712f609109e586f006872d5f46cbe20ec3fae00faaaa9c2a3d",
}
HELPER_PIN = "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
FLOOR = 2**31
MIN_FREE = {"workspace": float("inf"), "tmp": float("inf")}


def check_disk(scratch=HERE):
    for label, path in (("workspace", scratch), ("tmp", "/tmp")):
        MIN_FREE[label] = min(MIN_FREE[label], shutil.disk_usage(path).free)
        assert MIN_FREE[label] >= FLOOR, ("disk floor reached", label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def canon(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def paths():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*PINS, "build-receipt", "core-source"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path, help="new isolated output directory")
    a = parser.parse_args()
    output = a.scratch.parent.resolve(strict=True) / a.scratch.name
    assert output.parent.is_dir() and not output.exists() and not output.is_symlink()
    receipt = json.loads(a.build_receipt.read_text())
    assert (receipt["tree"], receipt["core_commit"], receipt["elf_sha256"]) == (
        TREE, UPSTREAM_BASE, PINS["cli"])
    pinned_paths = {name: getattr(a, name).resolve(strict=True) for name in PINS}
    for name, path in pinned_paths.items():
        assert PINS[name] == sha_file(path), name
    helper = subprocess.check_output([
        "git", "-C", str(a.core_source.resolve(strict=True)), "show",
        TREE + ":examples/modules/component_runtime.py",
    ])
    assert sha(helper) == HELPER_PIN
    hook_source={}
    sdk_pins={
      "worker.mjs":"731299aafcb7cf2745c1d77e0da6287b2a3a79d612df3d572e32c33b84a4d4c2",
      "hooks.mjs":"692a956bd033d69d83bf40eb855ef6cc6406b3d831db58edc44fb4de0d69c94f",
      "validation.mjs":"14dd7139012f84140edff1804c2d5325d0b0c0168471c7a3d9e221b141e4149c",
    }
    for name, expected in sdk_pins.items():
        text=subprocess.check_output(["git","-C",str(a.core_source),"show",
                    TREE+":examples/modules/hook-process/"+name])
        assert sha(text)==expected, name
        hook_source[name]=text
    return output, pinned_paths, helper, hook_source


@contextmanager
def instance(root, cli, label, profile):
    check_disk(root)
    token = secrets.token_hex(24)
    env = {k: str(root) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                                 "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC")
    args = [str(cli), "--config", str(profile), "--cwd", str(root), "--new-session",
            "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    with (root / (label + "-stderr.log")).open("wb") as stderr, subprocess.Popen(
            args, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=stderr,
    ) as proc:
        try:
            assert select.select([proc.stdout], [], [], 12)[0], ("no readiness", label)
            ready = json.loads(proc.stdout.readline())
            address = urllib.parse.urlsplit(ready["origin"])
            assert ready["type"] == "http_ready" and address.hostname == "127.0.0.1"

            def ask(method, path, body=None, expected=200):
                check_disk(root)
                con = http.client.HTTPConnection(address.hostname, address.port, timeout=15)
                try:
                    con.request(method, path, body=None if body is None else json.dumps(body),
                                headers={"Content-Type": "application/json",
                                         "Authorization": f"Bearer {token}"})
                    response = con.getresponse()
                    data = response.read(2**21)
                    assert response.status == expected, (label, method, path, response.status, data)
                    return json.loads(data)
                finally:
                    con.close()

            yield ask
            stop = ask("POST", "/request", {"type": "shutdown", "id": "stop"})
            assert stop["ok"] and proc.wait(timeout=8) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def wait_for(fn, what):
    until=time.monotonic()+8
    while time.monotonic()<until:
        v=fn()
        if v:return v
        time.sleep(.02)
    raise AssertionError(what)

def resumed_profile(cfg, subscribed):
    # Leaving the key absent means "subscribe to every event", not "off".
    # Keep both export and selected hook fixed; only remove its event subscription.
    result = deepcopy(cfg)
    assert result["modules"]["hook_events"]["compact"] == ["before_context"]
    if not subscribed:
        result["modules"]["hook_events"]["compact"] = []
    return result


def resume_observations(prior, after, turn_id, subscribed):
    assert prior.endswith(b"\n") and after.startswith(prior)
    suffix = [json.loads(line) for line in after[len(prior):].splitlines()]
    outcomes = [r for r in suffix if r["kind"] == "turn_settled"]
    assert len(outcomes) == 1 and outcomes[0]["turn_id"] == turn_id
    rows = [r for r in suffix if r.get("turn_id") == turn_id]
    assert not any(r["kind"] == "history_mutated" and r["payload"]["value"].get("compaction") is not None
                   for r in rows)
    modules = []
    for row in rows:
        if row["kind"] != "hook_invoked":
            continue
        value = row["payload"]["value"]
        trace = value.get("trace", value)
        event = trace["input"]["event"]
        if event["event"] == "before_context" and event["input"]["reason"] == "cold_context_probe":
            for step in trace["steps"]:
                assert step["outcome"]["status"] == "accepted"
                modules.append(step["module_id"])
    assert modules == (["compact"] if subscribed else []), modules
    return len(modules)


def run():
    parent, bins, helper, sdk = paths()
    check_disk(parent.parent)
    parent.mkdir(mode=0o700)
    results = []
    for case in ("valid", "valid_then_unsubscribe"):
        mode = "valid"
        subscribed = case == "valid"
        root = parent / case
        root.mkdir(mode=0o700)
        (root / "mode").write_text(mode)
        (root / "component_runtime.py").write_bytes(helper)
        for name, body in sdk.items():
            (root / name).write_bytes(body)
        for name in ("entry.mjs", "fixture.py"):
            shutil.copyfile(HERE / name, root / name)
        cfg = {"active_provider": "fake", "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
               "modules": {"workflow": "witness", "session_storage": "jsonl"},
               "components": {
                   "workflow-fixture": {"command": "/usr/bin/python3", "args": ["-B", str(root / "fixture.py")],
                       "exports": {"workflow": {"witness": {}}}},
                   "ref": {"command": str(bins["reference"]), "exports": {"model": {"fake": {}}}},
                   "storage": {"command": str(bins["storage"]), "exports": {"session_storage": {"jsonl": {}}}}},
               "module_config": {"model": {"fake": {"implementation": "fake"}}}}
        if mode != "off":
            cfg["modules"].update(hooks=["compact"], hook_events={"compact": ["before_context"]})
            cfg["components"]["hook-sdk"] = {"command": str(bins["node"]), "args": [str(root / "worker.mjs")],
                                                  "exports": {"hook": {"compact": {}}}}
            cfg["module_config"]["hook"] = {"compact": {"entry": str(root / "entry.mjs"), "settings": {"mode": mode}}}
        profile = root / "profile.json"
        profile.write_bytes(canon(cfg))
        with instance(root, bins["cli"], mode, profile) as ask:
            new = ask("POST", "/new-session", {"id": "new"})
            assert new["ok"], new
            session = Path(new["output"]["session_dir"])
            assert session.is_relative_to(root)
            journal = session / "journal.jsonl"
            address = "?" + urllib.parse.urlencode({"session_dir": str(session)})
            record = None
            for count, prompt in enumerate(("oldest seed", "retained seed", "compact request first; compact request second"), 1):
                run_id = str(uuid.uuid4())
                ack = ask("POST", "/send-async", {"id": run_id, "session_dir": str(session), "text": prompt})
                assert ack["ok"] and ack["output"]["accepted"] and ack["output"]["run_id"] == run_id, ack
                def settled():
                    if not journal.exists():
                        return None
                    try:
                        rows = [json.loads(line) for line in journal.read_text().splitlines()]
                    except json.JSONDecodeError:
                        return None
                    ends = [r for r in rows if r["kind"] == "turn_settled"]
                    return len(ends) == count and ends[-1]
                record = wait_for(settled, "turn not persisted")
                st = record["payload"]["value"]
                if count < 3 or mode in ("off", "valid"):
                    assert st["status"] == "success", (mode, st)
                else:
                    assert st["status"] == "error", (mode, st)
                expected_length = count * 2 - int(count == 3 and mode in ("old_identity", "stale_target"))
                def visible():
                    view = chat_rows(ask, address)
                    if len(view) == expected_length and all(row["message_id"] is not None for row in view):
                        return view
                view = wait_for(visible, "resident transcript not settled")
        assert record is not None
        prior = journal.read_bytes()
        digest = sha(prior)
        original = "compact request first; compact request second"
        live_texts = [row["text"] for row in view]
        assert live_texts == ["oldest seed", "reply: oldest seed", "retained seed", "reply: retained seed", original] + (
            ["reply: " + original] if mode in ("off", "valid") else [])
        journal_rows = [json.loads(line) for line in prior.splitlines()]
        target = [r for r in journal_rows if r["turn_id"] == record["turn_id"]]
        compactions = [r for r in target if r["kind"] == "history_mutated"
                       and r["payload"]["value"].get("compaction") is not None]
        hooks = [r for r in target if r["kind"] == "hook_invoked"]
        error_text = record["payload"]["value"]["error"]
        prepares = []
        for row in hooks:
            v = row["payload"]["value"]
            trace = v.get("trace", v)
            if trace["input"]["event"]["event"] == "before_context":
                assert trace["input"]["cwd"] == str(root)
                prepares.append(trace)
        report = {"case": case, "durable_status": record["payload"]["value"]["status"],
                  "hook_invocations": len(prepares), "durable_compaction_checkpoints": len(compactions)}
        assert len(prepares) == (0 if mode == "off" else 1)
        assert len(compactions) == (1 if mode == "valid" else 0)
        if mode in ("valid", "stale_target"):
            step, = prepares[0]["steps"]
            assert step["outcome"]["status"] == "accepted"
            assert step["outcome"]["response"]["output"]["summary"] == "summary(first,second)"
        if mode == "valid":
            cp, = compactions
            entry = cp["payload"]["value"]
            assert entry["mutation"] == "checkpoint" and hooks[0]["session_seq"] < cp["session_seq"]
            report["checkpoint_counts"] = [entry["compaction"]["input_messages"],
                                           entry["compaction"]["output_messages"]]
            assert report["checkpoint_counts"] == [5, 3]
            assert entry["messages"] == step["outcome"]["response"]["output"]["messages"]
            kept = entry["messages"][:2]
            pre = [m for r in journal_rows if r["kind"] == "history_mutated" and r["session_seq"] < cp["session_seq"]
                   for m in r["payload"]["value"]["messages"]]
            assert kept == pre[2:4] and pre[-1]["id"] == view[4]["message_id"]
            derived = entry["messages"][2]
            assert derived["id"] not in {m["id"] for m in pre}
            assert derived["parts"][0]["part_id"] not in {part["part_id"] for m in pre for part in m["parts"]}
            assert entry["compaction"]["user_message_replacements"] == [
                {"source_message_id": view[4]["message_id"], "replacement_message_id": derived["id"]}]
            assert derived["role"] == "User" and derived["parts"][0]["provenance"] == "compactor"
            assert derived["parts"][0]["payload"]["Text"]["text"] == "summary(first,second)"
            report["original_ui_user_message_kept"] = True
            report["derived_user_id_distinct"] = True
        if mode == "old_identity":
            assert "context preparation changes a preceding hook message identity" in error_text
            report["expected_rejection"] = "message identity"
        elif mode == "stale_target":
            assert "stale context preparation target" in error_text
            report["expected_rejection"] = "checkpoint revision"
        else:
            assert error_text is None
        # Same config file and directories; do this only after the old Core exits.
        profile.write_bytes(canon(resumed_profile(cfg, subscribed)))
        with instance(root, bins["cli"], "fresh", profile) as cold:
            cold_view = chat_rows(cold, address)
            assert cold_view == view, (mode, cold_view, view)
            analysis = cold("GET", "/analysis" + address)["selected"]
            assert analysis["turn_id"] == record["turn_id"] and analysis["error"] == error_text
            assert sha_file(journal) == digest
            resumed = cold("POST", "/resume", {"id": "resume", "session_dir": str(session)})
            assert resumed["ok"], resumed
            rid = str(uuid.uuid4())
            ack = cold("POST", "/send-async", {"id": rid, "session_dir": str(session), "text": "fresh continuation"})
            assert ack["ok"] and ack["output"]["accepted"] and ack["output"]["run_id"] == rid, ack
            def continued():
                rows = [json.loads(line) for line in journal.read_text().splitlines()]
                ends = [r for r in rows if r["kind"] == "turn_settled"]
                return len(ends) == 4 and ends[-1]
            end = wait_for(continued, "new process did not finish continued turn")
            settled = end["payload"]["value"]
            assert settled["status"] == "success" and settled["output"]["text"] == "reply: fresh continuation", settled
            def final_visible():
                final = chat_rows(cold, address)
                if len(final) != len(view) + 2 or not all(row["message_id"] is not None for row in final):
                    return None
                assert final[:len(view)] == view
                assert [r["text"] for r in final[-2:]] == ["fresh continuation", "reply: fresh continuation"]
                return final
            wait_for(final_visible, "final chat projection")
        report["cold_before_context_steps"] = resume_observations(
            prior, journal.read_bytes(), end["turn_id"], subscribed)
        assert not any(r["kind"].startswith("model_request") for r in
                       [json.loads(line) for line in journal.read_text().splitlines()])
        report["fresh_core_same_transcript_and_valid_continuation"] = True
        report["read_only_open_left_journal_unchanged_and_continuation_appended"] = True
        results.append(report)
    print(json.dumps({"tree": TREE, "pins": PINS, "cases": results, "minimum_free_bytes": MIN_FREE}, indent=2))

def chat_rows(ask, address):
    return [row for row in ask("GET", "/history" + address) if row["role"] in ("user", "assistant")]

if __name__ == "__main__":
    run()
