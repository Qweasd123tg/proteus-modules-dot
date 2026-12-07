#!/usr/bin/env python3
"""Smoke exact non-libtest Core/Modules binaries using only synthetic local state."""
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

REFERENCE_SHA = "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"
LIMIT = 1 << 20
REDACT = "<test-http-token>"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def pinned_elf(path, sha):
    path = path.resolve(strict=True)
    require(path.is_file() and os.access(path, os.X_OK), "expected an executable file")
    with path.open("rb") as stream:
        require(stream.read(4) == b"\x7fELF", "expected a real Linux ELF")
        stream.seek(0)
        require(hashlib.file_digest(stream, "sha256").hexdigest() == sha, "ELF SHA-256 mismatch: " + path.name)
    return path


def directory(path):
    path.mkdir(mode=0o700)
    return path


def bare_env(root):
    return {
        "PATH": "/usr/bin:/bin",
        "LANG": "C",
        "HOME": str(directory(root / "home")),
        "TMPDIR": str(directory(root / "tmp")),
        "XDG_CONFIG_HOME": str(directory(root / "xdg-config")),
        "XDG_CACHE_HOME": str(directory(root / "xdg-cache")),
        "XDG_DATA_HOME": str(directory(root / "xdg-data")),
        "XDG_STATE_HOME": str(directory(root / "xdg-state")),
        "XDG_RUNTIME_DIR": str(directory(root / "xdg-runtime")),
    }


def capture(output):
    n = os.fstat(output.fileno()).st_size
    require(n <= LIMIT, "unexpectedly large process output")
    return os.pread(output.fileno(), n, 0).decode("utf-8", errors="replace")


def reap_on_error(child):
    if child.poll() is None:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    child.wait(timeout=5)


def probe(label, args, root, env):
    with tempfile.TemporaryFile(dir=root) as out, tempfile.TemporaryFile(dir=root) as err:
        child = subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        try:
            return {"exit": child.wait(timeout=12), "stdout": capture(out), "stderr": capture(err)}
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(f"{label} timed out") from e
        finally:
            reap_on_error(child)


def command_surface(root, env, core, storage):
    commands = {
        "core_version": [core, "--version"],
        "core_help": [core, "--help"],
        "http_usage": [core, "server", "http", "--help"],
        "storage_version": [storage, "--version"],
        # Modules is a worker, not a Clap CLI. This records native EOF
        # behavior on absent input rather than assuming a help page exists.
        "storage_help_eof": [storage, "--help"],
    }
    outcome = {key: probe(key, args, root, env) for key, args in commands.items()}
    version = re.compile(r"\d+\.\d+\.\d+(?:[-+][\w.-]+)?")
    for key, name in (("core_version", "proteus"), ("storage_version", "proteus-session-storage-module")):
        item = outcome[key]
        require(item["exit"] == 0 and item["stdout"].startswith(name + " ") and version.search(item["stdout"]),
                f"{key}: not the ordinary product binary ({item})")
    help_page = outcome["core_help"]
    # Clap displays argv[0]'s basename: ignore deterministic output renames.
    help_page["stdout"] = help_page["stdout"].replace("\nUsage: " + core.name + " ", "\nUsage: proteus ", 1)
    require(help_page["exit"] == 0 and "Usage: proteus" in help_page["stdout"] and all(
        flag in help_page["stdout"] for flag in ("--config", "--resume-session", "--new-session", "--version")
    ), "unexpected Core command surface")
    http_page = outcome["http_usage"]
    require(http_page["exit"] > 0 and "usage: proteus server http " in http_page["stderr"]
            and "--ready-stdout" in http_page["stderr"], "unexpected HTTP command surface")
    worker_help = outcome["storage_help_eof"]
    require(worker_help["exit"] > 0 and "missing initialize request" in worker_help["stderr"]
            and not worker_help["stdout"], "unexpected ordinary storage --help/EOF behavior")
    return outcome


def write_profile(path, workspace, storage, reference, backend):
    cfg = {
        "profile": {"name": "e2d36-smoke"},
        "permissions": {"mode": "normal"},
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model", "stream": True}},
        "modules": {"session_storage": backend},
        "tools": {"enabled": []},
        "components": {
            "e2d36-stock-storage": {
                "command": str(storage), "cwd": str(workspace), "handshake_timeout_ms": 5000,
                "exports": {"session_storage": {backend: {"timeout_ms": 5000}}},
            },
            "e2d36-local-reference": {
                "command": str(reference), "cwd": str(workspace), "handshake_timeout_ms": 5000,
                "exports": {"model": {"fake": {}}},
            },
        },
        "module_config": {"model": {"fake": {"implementation": "fake", "stream_delay_ms": 1}}},
    }
    path.write_text(json.dumps(cfg), encoding="utf-8")


def request(port, token, path, data=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    try:
        conn.request("GET" if data is None else "POST", path,
                     None if data is None else json.dumps(data), headers)
        response = conn.getresponse()
        body = response.read(LIMIT + 1)
        require(response.status == 200 and len(body) <= LIMIT, f"{path.split('?')[0]}: HTTP {response.status}")
        return json.loads(body)
    finally:
        conn.close()


def ready_port(lines):
    rows = [json.loads(line) for line in lines.split("\n")[:-1] if line.startswith("{")]
    if not rows:
        return None
    row, = rows
    require(set(row) == {"type", "origin"} and row["type"] == "http_ready", "unexpected readiness record")
    match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]+)", row["origin"])
    require(match and 0 < int(match[1]) <= 65535, "readiness not on loopback")
    return int(match[1])


def server(core, profile, workspace, lane, env):
    token = secrets.token_hex(32)
    args = [core, "--config", profile, "--cwd", workspace,
            "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    with tempfile.TemporaryFile(dir=lane) as out, tempfile.TemporaryFile(dir=lane) as err:
        child = subprocess.Popen(args, cwd=workspace, env=env, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        try:
            end = time.monotonic() + 20
            while (port := ready_port(capture(out))) is None:
                if child.poll() is not None or time.monotonic() > end:
                    diag = capture(err)[-1800:].replace(token, REDACT)
                    raise RuntimeError(f"ordinary HTTP did not become ready (exit {child.returncode}): {diag}")
                time.sleep(0.02)
            bootstrap = request(port, token, "/bootstrap")
            require(bootstrap["cwd"] == str(workspace), "wrong workspace")
            raw_slot = bootstrap["session_dir"]
            require(isinstance(raw_slot, str), "missing session directory")
            slot = Path(raw_slot)
            store = profile.parent / "sessions"
            # Fresh ordinary chats are lazy: a live directory name can
            # exist in the server before a journal is materialized.
            require(slot.is_absolute() and slot.is_relative_to(store) and slot.resolve() == slot,
                    "ordinary startup selected something outside the generated workspace")
            require(not slot.exists(), "blank ordinary startup unexpectedly materialized a saved chat")
            view = request(port, token, "/conversation?" + urlencode({"session_dir": str(slot)}))
            sid = view["source"]["session_id"]
            require(str(uuid.UUID(sid)) == sid and uuid.UUID(sid).int != 0, "bad durable session UUID")
            require(view["conversation"]["messages"] == [], "not a blank synthetic chat")
            # This reads the backing store's ordinary workspace session
            # catalog, in addition to checking the live current chat.
            roster = request(port, token, "/sessions")
            require(isinstance(roster, list) and len(roster) == 1 and
                    roster[0]["session_id"] == sid and roster[0]["session_dir"] == str(slot),
                    "ordinary synthetic session catalog changed")
            response = request(port, token, "/shutdown", {"id": "e2d36-test-shutdown"})
            require(response.get("ok") is True and child.wait(timeout=8) == 0
                    and ready_port(capture(out)) == port, "unclean ordinary shutdown")
            return slot, sid
        finally:
            reap_on_error(child)


def ordinary_scenario(root, core, storage, reference, backend):
    lane = directory(root / backend)
    env = bare_env(lane)
    workspace = directory(lane / "workspace")
    config = directory(lane / "config") / "profile.json"
    write_profile(config, workspace, storage, reference, backend)
    raw_config = config.read_bytes()
    listing = probe("modules list", [core, "--config", config, "--cwd", workspace, "modules", "list"],
                    lane, env)
    require(listing["exit"] == 0 and backend in listing["stdout"], f"ordinary module discovery failed: {listing}")
    first = server(core, config, workspace, lane, env)
    second = server(core, config, workspace, lane, env)
    require(first[1] != second[1] and not first[0].exists() and not second[0].exists(),
            "ordinary blank chat was persisted or reused despite no sends")
    require(config.read_bytes() == raw_config, "synthetic configuration changed")
    return {"configured_storage": backend, "ready_records_per_launch": 1, "fresh_launches": 2,
            "distinct_blank_chat_ids": True, "empty_history_on_both": True, "blank_chats_not_persisted": True,
            "profile_unchanged": True, "ordinary_catalog_consistent": True, "clean_shutdown_on_both": True}


def run_profile(root, core, storage, reference, args):
    env = bare_env(directory(root / "probe"))
    surface = command_surface(root, env, core, storage)
    cold = {} if args.probe_only else {
        backend: ordinary_scenario(root, core, storage, reference, backend)
        for backend in ("jsonl", "sqlite")
    }
    return {"command_surface": surface, "ordinary_http": cold}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--core-sha256", required=True)
    p.add_argument("--storage", type=Path, required=True)
    p.add_argument("--storage-sha256", required=True)
    p.add_argument("--reference", type=Path)
    p.add_argument("--reference-sha256", default=REFERENCE_SHA)
    p.add_argument("--baseline-core", type=Path)
    p.add_argument("--baseline-core-sha256")
    p.add_argument("--baseline-storage", type=Path)
    p.add_argument("--baseline-storage-sha256")
    p.add_argument("--probe-only", action="store_true")
    a = p.parse_args()
    comparison = (a.baseline_core, a.baseline_core_sha256, a.baseline_storage, a.baseline_storage_sha256)
    if any(comparison) and not all(comparison):
        p.error("supply both baseline ELFs and both baseline digests")
    if not a.reference and not a.probe_only:
        p.error("--reference is required for the synthetic ordinary HTTP smoke")
    os.umask(0o077)
    core = pinned_elf(a.core, a.core_sha256)
    storage = pinned_elf(a.storage, a.storage_sha256)
    reference = pinned_elf(a.reference, a.reference_sha256) if a.reference else None
    with tempfile.TemporaryDirectory(prefix="proteus-e2d36-", dir="/tmp") as tmp:
        root = Path(tmp)
        candidate = run_profile(directory(root / "candidate"), core, storage, reference, a)
        report = {"scope": "real executable CLI and optional ordinary synthetic HTTP; not migrated chat or installation",
                  "candidate_core_sha256": a.core_sha256, "candidate_storage_sha256": a.storage_sha256,
                  "reference_sha256": a.reference_sha256 if reference else None, "candidate": candidate}
        if all(comparison):
            base = run_profile(directory(root / "baseline"),
                               pinned_elf(a.baseline_core, a.baseline_core_sha256),
                               pinned_elf(a.baseline_storage, a.baseline_storage_sha256), reference, a)
            common = ("core_help", "http_usage", "storage_help_eof")
            changes = [name for name in common if base["command_surface"][name] != candidate["command_surface"][name]]
            report.update({"baseline_core_sha256": a.baseline_core_sha256,
                           "baseline_storage_sha256": a.baseline_storage_sha256,
                           "baseline": base, "changed_cli_probes": changes,
                           "ordinary_http_outcomes_equal": base["ordinary_http"] == candidate["ordinary_http"]
                           if not a.probe_only else None})
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
