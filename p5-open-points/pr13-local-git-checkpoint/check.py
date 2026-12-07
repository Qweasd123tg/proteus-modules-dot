"""Exact native Core: explicit opt-in BeforeStop Git checkpoint in a newly created synthetic Git workspace."""
import argparse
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
from git_scope import AFTER, NAME, REF, current, git, repo_init

HERE = Path(__file__).resolve().parent
TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
UPSTREAM_BASE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "node": "acbe4b8d9153b841ed0697cbfc4f93e767386620edb745ab9358306c0a6f31aa",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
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
    args = [str(cli), "--config", str(profile), "--cwd", str(root / "repo"), "--new-session",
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

def run():
    parent, bins, helper, sdk = paths()
    check_disk(parent.parent)
    parent.mkdir(mode=0o700)
    reports = []
    for mode in ("off", "deny", "allow"):
        root = parent / mode
        root.mkdir(mode=0o700)
        repo_init(root)
        repo = root / "repo"
        def initial_invariants():
            return {"head": git(root, "rev-parse", "HEAD"), "index": sha_file(repo / ".git" / "index"),
                    "files": {name: sha_file(repo / name) for name in (NAME, "unrelated", "untracked")}}
        untouched = initial_invariants()
        assert current(root) is None and not git(root, "remote")
        (root / "component_runtime.py").write_bytes(helper)
        for name, body in sdk.items():
            (root / name).write_bytes(body)
        for name in ("fixture.py", "git_scope.py", "entry.mjs"):
            shutil.copyfile(HERE / name, root / name)
        if mode == "allow":
            (root / "allow").touch()
        def fixture(slot, name):
            return {"command": "/usr/bin/python3", "args": ["-B", str(root / "fixture.py")],
                    "exports": {slot: {name: {}}}}
        tool = "fixture_git_checkpoint"
        hook = "checkpoint"
        cfg = {"active_provider": "fake", "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
               "tools": {"enabled": [tool]}, "modules": {"workflow": "witness", "policy": "gate",
               "session_storage": "jsonl"},
               "components": {"workflow-fixture": fixture("workflow", "witness"),
                   "tool-fixture": fixture("tool", tool), "fixture-policy": fixture("policy", "gate"),
                   "ref": {"command": str(bins["reference"]), "exports": {"model": {"fake": {}}}},
                   "storage": {"command": str(bins["storage"]), "exports": {"session_storage": {"jsonl": {}}}}},
               "module_config": {"model": {"fake": {"implementation": "fake"}}}}
        if mode != "off":
            cfg["modules"].update(hooks=[hook], hook_events={hook: ["before_stop"]})
            cfg["components"]["hook-sdk"] = {"command": str(bins["node"]),
                "args": [str(root / "worker.mjs")], "exports": {"hook": {hook: {}}}}
            cfg["module_config"]["hook"] = {hook: {"entry": str(root / "entry.mjs"), "settings": {"mode": mode}}}
        profile = root / "profile.json"
        profile.write_bytes(canon(cfg))
        with instance(root, bins["cli"], mode, profile) as ask:
            new = ask("POST", "/new-session", {"id": "new"})
            assert new["ok"], new
            session = Path(new["output"]["session_dir"])
            assert session.is_relative_to(root)
            journal = session / "journal.jsonl"
            address = "?" + urllib.parse.urlencode({"session_dir": str(session)})
            rid = str(uuid.uuid4())
            ack = ask("POST", "/send-async", {"id": rid, "session_dir": str(session), "text": "checkpoint probe"})
            assert ack["ok"] and ack["output"]["run_id"] == rid and ack["output"]["accepted"], ack
            def settled():
                if not journal.exists():
                    return None
                try:
                    rows = [json.loads(line) for line in journal.read_text().splitlines()]
                except json.JSONDecodeError:
                    return None
                return [r for r in rows if r["kind"] == "turn_settled"]
            record, = wait_for(settled, "no persisted settlement")
            outcome = record["payload"]["value"]
            assert outcome["status"] == "success" and outcome["output"]["text"] == "candidate complete", outcome
        digest = sha_file(journal)
        ref = current(root)
        assert (ref is not None) == (mode == "allow")
        with instance(root, bins["cli"], "fresh", profile) as fresh:
            view = fresh("GET", "/analysis" + address)["selected"]
            assert view["task"]["text"] == "checkpoint probe" and view["turn_id"] == record["turn_id"], view
            assert view["output"]["text"] == "candidate complete" and view["error"] is None, view
        assert ref == current(root) and digest == sha_file(journal)
        assert untouched == initial_invariants() and not git(root, "remote")
        markers = root / "tool-invocations"
        cold = [json.loads(line) for line in journal.read_text().splitlines()]
        assert [r for r in cold if r["kind"] == "turn_settled"] == [record]
        results = [r for r in cold if r["kind"] == "tool_result_recorded"]
        calls = [r for r in cold if r["kind"] == "tool_call_recorded"]
        hooks = [r for r in cold if r["kind"] == "hook_invoked"]
        resolutions = []
        if mode != "off":
            hook_row, = hooks
            trace = hook_row["payload"]["value"]["trace"]
            assert trace["input"]["cwd"] == str(repo)
            assert trace["input"]["event"]["event"] == "before_stop"
            step, = trace["steps"]
            assert step["module_id"] == hook and step["outcome"]["status"] == "accepted"
            candidate, = [r for r in cold if r["kind"] == "history_mutated"
                          and r["payload"]["value"]["mutation"] == "checkpoint"]
            assert candidate["session_seq"] < min(c["session_seq"] for c in calls)
            assert max(r["session_seq"] for r in results) < hook_row["session_seq"] < record["session_seq"]
            for call in calls:
                payload = call["payload"]["value"]
                assert payload["call"]["name"] == tool and payload["call"]["args"] == {}
                phase = payload["phase"]
                if phase["phase"] == "requested":
                    assert phase["owner"] == {"owner": "hook", "invocation_id": step["invocation_id"]}
                else:
                    assert phase["phase"] == "resolved"
                    resolutions.append(phase["resolution"]["decision"])
        log = repo / ".git" / "logs" / REF
        receipt = None
        if mode == "allow":
            assert resolutions == ["allowed", "allowed"]
            assert markers.read_text().splitlines() == ["created", "unchanged"]
            old_oid, new_oid, *_ = log.read_text().splitlines()[0].split()
            assert len(log.read_text().splitlines()) == 1 and old_oid == "0" * 40 and new_oid == ref.decode()
            owner = "/".join(record[x] for x in ("session_id", "thread_id", "turn_id"))
            assert git(root, "show", "-s", "--format=%s", REF).decode() == "Proteus synthetic checkpoint " + owner
            res = [r["payload"]["value"]["result"] for r in results]
            s1, s2 = [item["metadata"]["git_checkpoint"] for item in res]
            assert [s1["status"], s2["status"]] == ["created", "unchanged"]
            assert res[0]["ok"] and res[1]["ok"] and res[0]["call_id"] != res[1]["call_id"]
            assert s1["commit"] == s2["commit"] == ref.decode()
            assert s1["tree"] == s2["tree"] == git(root, "rev-parse", REF + "^{tree}").decode()
            assert git(root, "show", REF + ":" + NAME) == AFTER.strip()
            assert git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", REF).decode().splitlines() == [NAME]
            assert git(root, "rev-parse", REF + "^") == untouched["head"]
            receipt = {"first": s1["status"], "repeat_same_turn": s2["status"],
                       "same_commit_tree": True, "root_and_turn_attributed": True}
        elif mode == "deny":
            assert resolutions == ["policy_denied"] and not markers.exists() and not log.exists()
            denied, = [r["payload"]["value"]["result"] for r in results]
            assert not denied["ok"] and denied["error"] == "fixture policy denies Git effect"
        else:
            assert not markers.exists() and not log.exists() and not calls and not results and not hooks
        reports.append({"case": mode, "private_ref_exists": bool(ref), "one_durable_success": True,
                        "tool_results": len(results), "hook_records": len(hooks), "structured_effect_receipt": receipt, "policy_resolutions": resolutions,
                        "head_index_worktree_unchanged": True, "fresh_core_read_same_turn_and_no_second_effect": True})
    print(json.dumps({"tree": TREE, "pins": PINS, "git_sha256": sha_file(Path("/usr/bin/git")),
                      "cases": reports, "minimum_free_bytes": MIN_FREE}, indent=2))

if __name__ == "__main__":
    run()
