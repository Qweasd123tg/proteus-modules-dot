"""Fixed headless package-contract validation, no build or external services."""
import argparse
import os
import time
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
TREE = "b657aa95ab8ef9e92f8a7f65aa19925a17960733"
UPSTREAM_BASE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
PINS = {
    "cli": "ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}
HELPER_PIN = "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
FLOOR = 2**31
MIN_FREE = {"workspace": float("inf"), "tmp": float("inf")}


def check_disk():
    for label, path in (("workspace", HERE), ("tmp", "/tmp")):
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
    parser.add_argument("--run", required=True, help="new isolated directory name next to check.py")
    a = parser.parse_args()
    assert a.run not in ("", ".", "..") and Path(a.run).name == a.run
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
    return HERE / a.run, pinned_paths, helper


@contextmanager
def instance(root, cli, label, profile):
    check_disk()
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
                check_disk()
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


def check(condition, message):
    if not condition:
        raise RuntimeError(message)

def report(kind, **fields):
    print(json.dumps({"phase": kind, **fields}, sort_keys=True), flush=True)

class Peer:
    def __init__(self, proc, pipe):
        self.proc, self.pipe = proc, pipe
        self.buffer, self.past = b"", []

    def send(self, msg_type, rid, **data):
        payload = json.dumps({"type": msg_type, "id": rid, **data}) + "\n"
        self.proc.stdin.write(payload.encode())

    def next(self, deadline):
        while b"\n" not in self.buffer:
            remain = deadline - time.monotonic()
            check(remain > 0 and select.select([self.pipe], [], [], remain)[0], "stdio timeout")
            more = os.read(self.pipe, 65536)
            check(more, f"stdio EOF (exit={self.proc.poll()})")
            self.buffer += more
            check(len(self.buffer) < 4 << 20, "oversized stdio output")
        raw, self.buffer = self.buffer.split(b"\n", 1)
        return json.loads(raw)

    def wait_for(self, matches):
        for index, item in enumerate(self.past):
            if matches(item):
                return self.past.pop(index)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            item = self.next(deadline)
            if matches(item):
                return item
            check(len(self.past) < 1000, "unexpected excessive waiting events")
            self.past.append(item)
        raise RuntimeError("expected stdio condition never arrived")

    def response(self, rid):
        return self.wait_for(lambda value: value.get("type") == "response" and value.get("id") == rid)

    def event(self, name):
        return self.wait_for(lambda value: value.get("type") == "event" and value.get("event", {}).get("type") == name)["event"]

    def need(self, rid):
        ans = self.response(rid)
        check(ans.get("ok") is True, f"{rid} failed: {ans}")
        return ans.get("output")

    def stop(self):
        self.send("shutdown", "stop")
        self.need("stop")
        check(self.proc.wait(timeout=15) == 0, "Core did not exit cleanly")
        self.proc.stdin.close()
        check(select.select([self.pipe], [], [], 5)[0], "stdio remained open after Core exited")
        remaining = self.buffer + os.read(self.pipe, 4096)
        check(len(remaining) < 4096 and select.select([self.pipe], [], [], 1)[0]
              and os.read(self.pipe, 4096) == b"", "missing stdout EOF")
        check(all(json.loads(line).get("type") == "event" for line in remaining.splitlines()),
              "unexpected response after shutdown")


@contextmanager
def start(cli, work, profile, label, selector):
    env = {key: str(work) for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                                      "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC")
    with (work / f"{label}-stderr.log").open("wb") as stderr:
        proc = subprocess.Popen([str(cli), "--config", str(profile), "--cwd", str(work),
                                 *selector, "server", "stdio"], cwd=work, env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr, bufsize=0)
        try:
            yield Peer(proc, proc.stdout.fileno())
        except Exception:
            report("stderr", role=label, tail=(work / f"{label}-stderr.log").read_text(errors="replace")[-2400:])
            raise
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            proc.stdout.close()
            proc.stdin.close()





def main():
    check_disk()
    root, bins, helper = paths()
    root.mkdir(mode=0o700)
    (root / "component_runtime.py").write_bytes(helper)
    source = (HERE / "fixed-peer.py").read_text()
    def install(label):
        out = root / label / "bin" / "p19-probe"
        out.parent.mkdir(parents=True)
        out.write_text("#!/usr/bin/python3 -B\n" + source.replace(
            '"__ROLE__"', repr(label)).replace('"__FIXTURE_ROOT__"', repr(str(root))))
        out.chmod(0o500)
        return out
    peers = {label: install(label) for label in ("A", "workflow", "policy")}
    a = peers["A"]

    def desc(p, slot, mid):
        return {"command": str(p), "exports": {slot: {mid: {}}}}

    profile = root / "profile.json"
    cfg = {
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "tools": {"enabled": ["p19_live_probe"]},
        "modules": {"workflow": "live_fixture", "policy": "live_read_only", "session_storage": "jsonl"},
        "components": {"workflow": desc(peers["workflow"], "workflow", "live_fixture"),
                       "policy": desc(peers["policy"], "policy", "live_read_only"),
                       "probe-alias": desc(a, "tool", "example.live_probe"),
                       "test-model": desc(bins["reference"], "model", "fake"),
                       "test-store": desc(bins["storage"], "session_storage", "jsonl")},
        "module_config": {"model": {"fake": {"implementation": "fake"}}},
    }
    before = canon(cfg)
    profile.write_bytes(before)

    with start(bins["cli"], root, profile, "writer", ["--new-session"]) as peer:
        origin = peer.event("session_snapshot")["snapshot"]
        peer.send("config_summary", "select")
        session = Path(peer.need("select")["session_dir"])
        assert session.is_relative_to(root)
        peer.send("send", "turn", text="fixed P19 probe")
        output = peer.need("turn")
        expected = output["text"]
        assert expected.startswith("P19 "), output
        detail = json.loads(expected[4:])
        assert detail["version"] == "A" and isinstance(detail["pid"], int)
        peer.stop()
    # The original tool cannot be selected or run in the reader. Keep its
    # file as inert evidence outside the component directory, never execute it.
    parked = root / "retired-A"
    a.rename(parked)
    parked.chmod(0o400)
    del cfg["components"]["probe-alias"]
    cfg["tools"]["enabled"] = []
    profile.write_bytes(canon(cfg))
    assert not a.exists()
    journal = session / "journal.jsonl"
    frozen = journal.read_bytes()
    facts = [json.loads(line) for line in frozen.splitlines()]
    assert not any(f["kind"]=="model_request_recorded" for f in facts)
    q = "?" + urllib.parse.urlencode({"session_dir": str(session)})
    with instance(root, bins["cli"], "cold-reader", profile) as ask:
        def not_active():
            refusal = ask("GET", "/config/local" + q, expected=400)
            assert "session is not active" in refusal["error"], refusal
        not_active()
        canon_view = ask("GET", "/conversation" + q)
        assert canon_view["schema_version"] == 1
        assert canon_view["source"]["session_id"] == origin["session_id"]
        def match_text(m):
            return any(part.get("payload",{}).get("Text",{}).get("text") == expected for part in m["parts"])
        saved, = [m for m in canon_view["conversation"]["messages"] if match_text(m)]
        assert saved["role"] == "Assistant", saved
        full = ask("GET", "/history" + q)
        page = ask("GET", "/history/page" + q)
        def match_display(rows):
            row, = [row for row in rows if row["role"]=="assistant" and row["text"]==expected]
            assert row["message_id"] == saved["id"] and not row["streaming"]
            return row
        assert match_display(full) == match_display(page["messages"])
        not_active()
        assert journal.read_bytes() == frozen and not a.exists()
    assert journal.read_bytes() == frozen and not a.exists()
    assert profile.read_bytes() == canon(cfg)
    check_disk()
    proof = {"result":"pass","core_tree":TREE,"upstream_core_commit":UPSTREAM_BASE,"elf_sha256":PINS,
             "stdio_original_closed":True,"http_cold_reader_closed":True,
             "writer_tool":"A","reader_tool":"unregistered; binary absent",
             "saved_session_id_and_original_answer_match":True,
             "canonical_and_both_display_message_ids_match":True,
             "active_only_route_rejected_before_after_reads":[400,400],
             "journal_sha256_before_after": [sha(frozen),sha(journal.read_bytes())],
             "stored_model_requests":0,"fixture_template_sha256":sha(source.encode())}
    (root / "verification.json").write_bytes(canon(proof))
    print(json.dumps(proof,indent=2))
if __name__=="__main__":
    main()
