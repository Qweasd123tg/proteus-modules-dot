"""Exact native Core: public BeforeContext SQLite checkpoint compaction across a fresh process."""
import argparse
from copy import deepcopy
import time
import uuid
from contextlib import closing, contextmanager
import hashlib
import http.client
import json
import re
from pathlib import Path
import secrets
import select
import shutil
import sqlite3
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
FIRST_TREES = {
    TREE: PINS["cli"],
    "56778f4b31a8e5f243065a2edb7de51a767b0ba5": "605654860b5f6cb0307c8f3c5f824f6fe4488ff95e21192bcd203fbf986df362",
}
SUCCESSOR_TREE = "c67c5f8010688253f1b3a6f465aa3d97153e000d"
FIXTURE_PINS = {
    "fixture.py": "8da07b559a9977b9d29641ae8b80313b24d7495fefe1253fe5765977eb7e9fb5",
    "hook-a.mjs": "440faa2e43344c9f140fcc0f03155119e266d8dd103ebfd37a6475e4cb32bcaf",
    "hook-b.mjs": "ef2e195edff165c0ed830479a84d86b4cd56bb30812dd8272ccbcb3aaf4a1e7d",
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
    parser.add_argument("--successor-cli", type=Path)
    parser.add_argument("--successor-receipt", type=Path)
    parser.add_argument("--successor-sha256", help="independent build SHA-256 for the exact successor ELF")
    a = parser.parse_args()
    if not __debug__:
        parser.error("assertions must be enabled")
    split = (a.successor_cli is not None, a.successor_receipt is not None, a.successor_sha256 is not None)
    if any(split) and not all(split):
        parser.error("provide all three --successor-* arguments, or none")
    output = a.scratch.parent.resolve(strict=True) / a.scratch.name
    assert output.parent.is_dir() and not output.exists() and not output.is_symlink()
    receipt = json.loads(a.build_receipt.read_text())
    first_tree = receipt["tree"]
    if first_tree not in FIRST_TREES or receipt["core_commit"] != UPSTREAM_BASE:
        parser.error("first Core receipt is not a supported base/tree pair")
    first_pins = {**PINS, "cli": FIRST_TREES[first_tree]}
    assert receipt["elf_sha256"] == first_pins["cli"], "first Core receipt SHA"
    first = {"tree": first_tree, "core_commit": UPSTREAM_BASE, "elf_sha256": first_pins["cli"]}
    pinned_paths = {name: getattr(a, name).resolve(strict=True) for name in PINS}
    for name, path in pinned_paths.items():
        assert first_pins[name] == sha_file(path), name
    successor = first.copy()
    successor_path = pinned_paths["cli"]
    if all(split):
        if not re.fullmatch(r"[0-9a-f]{64}", a.successor_sha256):
            parser.error("expected lowercase SHA-256 for the independently built successor")
        if a.successor_sha256 == first["elf_sha256"]:
            parser.error("an upgrade requires two different Core ELFs")
        successor = {"tree": SUCCESSOR_TREE, "core_commit": UPSTREAM_BASE,
                     "elf_sha256": a.successor_sha256}
        newer_receipt = json.loads(a.successor_receipt.read_text())
        assert all(newer_receipt.get(k) == v for k, v in successor.items()), "successor build receipt"
        successor_path = a.successor_cli.resolve(strict=True)
        assert sha_file(successor_path) == successor["elf_sha256"], "successor Core ELF"
    transition = {"initial": first, "successor": successor, "different_executables": all(split)}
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
    return output, pinned_paths, helper, hook_source, successor_path, transition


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


def setup_profile(root, bins, name, entry):
    return {"active_provider": "fake", "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
            "modules": {"workflow": "witness", "session_storage": "sqlite",
                        "hooks": [name], "hook_events": {name: ["before_context"]}},
            "components": {"workflow-fixture": {"command": "/usr/bin/python3", "args": ["-B", str(root / "fixture.py")],
                                                "exports": {"workflow": {"witness": {}}}},
                           "hook-sdk": {"command": str(bins["node"]), "args": [str(root/"worker.mjs")],
                                        "exports": {"hook": {name: {}}}},
                           "ref": {"command": str(bins["reference"]), "exports": {"model": {"fake": {}}}},
                           "storage": {"command": str(bins["storage"]), "exports": {"session_storage": {"sqlite": {}}}}},
            "module_config": {"model": {"fake": {"implementation": "fake"}}, "hook": {name: {"entry": str(root/entry)}}}}


def snapshot(journal):
    # Only the test-created DB. A new read-only transaction observes committed WAL
    # data; immutable=1 or a stale read handle would not be valid while Core writes.
    if not journal.is_file():
        raise FileNotFoundError(journal)
    assert journal.resolve(strict=True) == journal
    with closing(sqlite3.connect(journal.as_uri()+"?mode=ro", uri=True, timeout=1)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        identity = db.execute("SELECT singleton, schema_version, session_id FROM journal_identity ORDER BY singleton").fetchall()
        rows = db.execute("SELECT sequence, record_id, payload FROM journal ORDER BY sequence").fetchall()
    if not identity and not rows:
        return None  # writer is between table creation and installing the identity
    (one, version, sid), = identity
    assert one == 1 and isinstance(version, int) and str(uuid.UUID(sid)) == sid
    for expect, (sequence, rid, payload) in enumerate(rows, 1):
        assert sequence == expect and str(uuid.UUID(rid)) == rid and type(payload) is bytes
        data = json.loads(payload)
        assert (data["session_seq"], data["record_id"], data["session_id"], data["schema_version"]) == (sequence, rid, sid, version)
    return (one, version, sid), tuple(rows)


def journal_rows(raw_rows):
    # For semantic checks only. Keep the original BLOB plus both SQL key columns
    # for the actual prefix comparison, without reserializing or normalizing.
    result = []
    for seq, rid, blob in raw_rows:
        r = json.loads(blob)
        result.append({"kind": r["entry"]["kind"], "payload": r["entry"]["payload"],
                       "turn_id": r["turn_id"], "record_id": rid})
    return result


def digest_rows(rows):
    # uint64 big-endian sequence; 16 UUID bytes; uint64 payload length; exact BLOB.
    digest = hashlib.sha256()
    for seq, rid, blob in rows:
        digest.update(seq.to_bytes(8, "big"))
        digest.update(uuid.UUID(rid).bytes)
        digest.update(len(blob).to_bytes(8, "big"))
        digest.update(blob)
    return digest.hexdigest()


def chat(ask, addr):
    return [r for r in ask("GET", "/history" + addr) if r["role"] in ("user", "assistant")]


def send(ask, session, addr, journal, n, prompt):
    rid = str(uuid.uuid4())
    ack = ask("POST", "/send-async", {"id": rid, "session_dir": str(session), "text": prompt})
    assert ack["ok"] and ack["output"]["accepted"] and ack["output"]["run_id"] == rid, ack
    def done():
        try:
            state = snapshot(journal)
            if state is None:
                return None
            ends = [r for r in journal_rows(state[1]) if r["kind"] == "turn_settled"]
        except sqlite3.OperationalError as exc:
            if getattr(exc, "sqlite_errorcode", 0) & 0xff in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) or (
                    n == 1 and str(exc) in ("no such table: journal", "no such table: journal_identity")):
                return None
            raise
        except FileNotFoundError:
            return None
        return len(ends) == n and ends[-1]
    outcome = wait_for(done, "turn still open")
    status = outcome["payload"]
    assert status["status"] == "success" and status["output"]["text"] == "reply: " + prompt, status
    def visible():
        view = chat(ask, addr)
        return len(view) == n*2 and all(r["message_id"] for r in view) and view
    return outcome, wait_for(visible, "chat transcript not settled")


def step_for(rows, turn, module_id, reason, root):
    def matches(r):
        if r["kind"] != "hook_invoked" or r["turn_id"] != turn:
            return False
        value = r["payload"]
        trace = value.get("trace", value)
        ev = trace["input"]["event"]
        return ev["event"] == "before_context" and ev["input"]["reason"] == reason
    hit, = filter(matches, rows)
    v = hit["payload"]
    trace = v.get("trace", v)
    assert trace["input"]["cwd"] == str(root)
    step, = trace["steps"]
    assert step["module_id"] == module_id and step["outcome"]["status"] == "accepted"
    return step["outcome"]["response"]


def run():
    root, bins, helper, sdk, successor_cli, transition = paths()
    check_disk(root.parent)
    root.mkdir(mode=0o700)
    (root/"component_runtime.py").write_bytes(helper)
    for name, data in sdk.items():
        (root/name).write_bytes(data)
    for name in ("fixture.py", "hook-a.mjs", "hook-b.mjs"):
        shutil.copyfile(HERE/name, root/name)
        assert sha_file(root/name) == FIXTURE_PINS[name], name
    assert sha_file(root/"hook-a.mjs") != sha_file(root/"hook-b.mjs")
    profile = root/"profile.json"
    a = setup_profile(root, bins, "compact", "hook-a.mjs")
    b = setup_profile(root, bins, "compact_b", "hook-b.mjs")
    # Strip only the selected hook's declaration; everything else (permissions,
    # workflow, model, storage, workdir, and serializer) must stay identical.
    def stripped(config):
        trimmed = deepcopy(config)
        selected, = trimmed["modules"].pop("hooks")
        assert trimmed["modules"].pop("hook_events") == {selected: ["before_context"]}
        assert trimmed["components"]["hook-sdk"]["exports"].pop("hook") == {selected: {}}
        assert set(trimmed["module_config"].pop("hook")) == {selected}
        return trimmed
    assert stripped(a) == stripped(b)
    prompts = ["oldest seed", "retained seed", "compact request first; compact request second"]
    profile.write_bytes(canon(a))
    with instance(root, bins["cli"], "initial", profile) as api:
        new = api("POST", "/new-session", {"id": "new"})
        assert new["ok"]
        # SessionStorage may reserve a directory without creating it until the first write.
        session = Path(new["output"]["session_dir"]).resolve(strict=False)
        assert session != root and session.is_relative_to(root)
        addr = "?" + urllib.parse.urlencode({"session_dir": str(session)})
        journal = session/"journal.sqlite"
        for n, prompt in enumerate(prompts, 1):
            settled, original_view = send(api, session, addr, journal, n, prompt)
            assert session.resolve(strict=True) == session
    assert [row["text"] for row in original_view] == [txt for p in prompts for txt in (p, "reply: " + p)]
    identity, prefix = snapshot(journal)
    assert prefix
    prefix_rows = journal_rows(prefix)
    def is_checkpoint(r):
        return r["kind"] == "history_mutated" and r["payload"].get("compaction") is not None
    cp, = filter(is_checkpoint, prefix_rows)
    entry = cp["payload"]
    response = step_for(prefix_rows, settled["turn_id"], "compact", "fixture_summary", root)
    assert cp["turn_id"] == settled["turn_id"] and entry["mutation"] == "checkpoint"
    assert entry["messages"] == response["output"]["messages"] and response["output"]["changed"]
    assert [entry["compaction"][k] for k in ("input_messages", "output_messages")] == [5, 3]
    derived = entry["messages"][2]
    assert derived["parts"][0]["provenance"] == "compactor"
    assert entry["compaction"]["user_message_replacements"] == [
        {"source_message_id": original_view[4]["message_id"], "replacement_message_id": derived["id"]}]
    marker = "successor_checkpoint:" + derived["id"] + ":" + derived["parts"][0]["part_id"]
    profile.write_bytes(canon(b))
    with instance(root, successor_cli, "successor", profile) as api:
        assert chat(api, addr) == original_view
        assert api("GET", "/analysis"+addr)["selected"]["turn_id"] == settled["turn_id"]
        assert snapshot(journal) == (identity, prefix)
        assert api("POST", "/resume", {"id": "resume", "session_dir": str(session)})["ok"]
        assert chat(api, addr) == original_view and snapshot(journal) == (identity, prefix)
        end, view = send(api, session, addr, journal, 4, "fresh continuation")
        assert view[:6] == original_view
        assert [r["text"] for r in view[6:]] == ["fresh continuation", "reply: fresh continuation"]
    final_identity, after = snapshot(journal)
    assert final_identity == identity and len(after) > len(prefix) and after[:len(prefix)] == prefix
    assert not (session / "journal.jsonl").exists()
    suffix = journal_rows(after[len(prefix):])
    assert [r["turn_id"] for r in suffix if r["kind"] == "turn_settled"] == [end["turn_id"]]
    assert not any(is_checkpoint(r) for r in suffix)
    rb = step_for(suffix, end["turn_id"], "compact_b", "cold_context_probe", root)
    # Both supported trace representations carry the diagnostics; the workflow
    # verified the full unchanged canonical messages at the actual call site.
    assert rb["action"] in ("context_preparation", "context_preparation_diagnostics")
    result = rb.get("output", rb.get("diagnostics"))
    assert result["skipped_reason"] == marker
    if "messages" in result:
        assert not result["changed"] and result["messages"][:3] == entry["messages"]
    assert not any(r["kind"].startswith("model_request") for r in prefix_rows + suffix)
    print(json.dumps({"tree": transition["initial"]["tree"],
                      "pins": {**PINS, "cli": transition["initial"]["elf_sha256"]},
                      "core_transition": transition, "case": "ordinary_sqlite_compactor_successor",
                      "old_export": "compact", "new_export": "compact_b", "checkpoint_record": cp["record_id"],
                      "storage":"sqlite", "journal_identity":identity, "prefix_rows":len(prefix),
                      "prefix_first_sequence":prefix[0][0], "prefix_last_sequence":prefix[-1][0],
                      "prefix_payload_bytes":sum(len(row[2]) for row in prefix),
                      "raw_keyed_prefix_sha256":digest_rows(prefix), "appended_rows":len(after)-len(prefix),
                      "checkpoint_size":[5,3], "resumed_without_rewriting_journal":True,
                      "chat_messages_before_after":[len(original_view),len(view)],
                      "positive_successor_marker":marker, "additional_checkpoints":0, "model_request_records":0}, indent=2))

if __name__ == "__main__":
    run()
