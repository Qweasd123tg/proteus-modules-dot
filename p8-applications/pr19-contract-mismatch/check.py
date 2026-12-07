"""Fixed headless package-contract validation, no build or external services."""
import argparse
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
    peers = {label: install(label) for label in ("A", "mismatch", "B", "workflow", "policy")}
    fixture_pins = {k: sha_file(v) for k, v in peers.items()}
    a, mismatch, b = (peers[label] for label in ("A", "mismatch", "B"))
    assert len({fixture_pins[label] for label in ("A", "mismatch", "B")}) == 3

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
    no_candidate_list = root / "mismatch-dispatched"
    candidate_init = root / "mismatch-initialized"

    def suffix(session):
        return "?" + urllib.parse.urlencode({"session_dir": session})

    def get_alias(snapshot):
        plugin, = [item for item in snapshot["plugins"] if item["id"] == "probe-alias"]
        return plugin["command"]

    def probe(ask, label):
        reply = ask("POST", "/new-session", {"id": label})
        assert reply["ok"], reply
        session = reply["output"]["session_dir"]
        ans = ask("POST", "/request" + suffix(session),
                  {"type": "send", "id": label, "text": "fixed P19 probe"})
        assert ans["ok"] and ans["output"]["text"].startswith("P19 "), ans
        worker = json.loads(ans["output"]["text"][4:])
        return session, worker["version"]

    def replace(ask, session, candidate, expected):
        return ask("POST", "/config/builder" + suffix(session),
                   {"component_packages": [{
                       "id": "probe-package", "command": [str(candidate)],
                       "exports": {"tool": ["example.live_probe"]},
                       "replace": [{"id": "probe-alias", "command": str(a),
                                    "expected_executable": str(a)}],
                   }]}, expected=expected)

    with instance(root, bins["cli"], "live", profile) as ask:
        session, first = probe(ask, "baseline")
        assert first == "A" and profile.read_bytes() == before
        denial = replace(ask, session, mismatch, 400)
        message = denial["error"]
        assert all(term in message for term in ("process module contract mismatch", "v7", "v6")), denial
        assert candidate_init.read_text() == "v6" and not no_candidate_list.exists()
        assert profile.read_bytes() == before
        live_session, live = probe(ask, "after-reject")
        assert live == "A" and get_alias(ask("GET", "/config/builder" + suffix(live_session))) == str(a)
        assert profile.read_bytes() == before
    assert profile.read_bytes() == before

    with instance(root, bins["cli"], "cold-a", profile) as ask:
        session, cold = probe(ask, "after-cold-reopen")
        assert get_alias(ask("GET", "/config/builder" + suffix(session))) == str(a)
        assert cold == "A" and profile.read_bytes() == before
        updated = replace(ask, session, b, 200)
        assert get_alias(updated) == str(b)
        cfg_b = json.loads(profile.read_bytes())
        assert cfg_b["components"]["probe-alias"]["command"] == str(b)
        _, compatible = probe(ask, "compatible-control")
        assert compatible == "B"
    persisted_b = profile.read_bytes()
    with instance(root, bins["cli"], "cold-b", profile) as ask:
        cold_session, cold_b = probe(ask, "control-cold-reopen")
        assert get_alias(ask("GET", "/config/builder" + suffix(cold_session))) == str(b)
        assert cold_b == "B"
    assert profile.read_bytes() == persisted_b
    assert not no_candidate_list.exists()
    assert {k: sha_file(v) for k, v in peers.items()} == fixture_pins
    check_disk()
    report = {
        "result": "pass",
        "core_candidate_tree": TREE,
        "core_upstream_base_commit": UPSTREAM_BASE,
        "executables_sha256": PINS,
        "core_fixture_runtime_sha256": HELPER_PIN,
        "fixed_fixture_template_sha256": sha(source.encode()),
        "incompatible_registration_http_status": 400,
        "incompatible_registration_error": "process module contract mismatch: expected v7, got v6",
        "same_basename_slot_id_and_composition": True,
        "incompatible_worker_initialized_but_received_no_post_initialize_dispatch": True,
        "rejected_attempt_profile_bytes_unchanged_through_cold_reopen": True,
        "active_implementation_baseline_after_rejected_install_after_cold_reopen": [first, live, cold],
        "compatible_registration_http_status": 200,
        "active_implementation_after_compatible_install_after_cold_reopen": [compatible, cold_b],
        "compatible_profile_unchanged_after_cold_reopen": True,
        "process_exit_codes": [0, 0, 0],
        "minimum_sampled_free_bytes": MIN_FREE,
    }
    (root / "verification.json").write_bytes(canon(report))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
