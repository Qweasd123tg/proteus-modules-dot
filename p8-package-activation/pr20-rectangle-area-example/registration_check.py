#!/usr/bin/env python3
"""Register a staged example through Core, in an isolated fake-model profile."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import select
import subprocess
import tempfile
import tomllib
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from package_check import ID, MODULE, TOOL, need, validate


@contextmanager
def server(command, env, work, session):
    token = secrets.token_hex(24)
    args = command + ["--resume-session", str(session), "server", "http", "--host", "127.0.0.1",
                      "--port", "0", "--token", token, "--ready-stdout"]
    with tempfile.TemporaryFile(dir=work, mode="w+") as err:
        proc = subprocess.Popen(args, env=env, cwd=work, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=err, text=True)
        try:
            need(select.select([proc.stdout], [], [], 15)[0], "HTTP readiness timed out")
            ready = json.loads(proc.stdout.readline())
            parsed = urlsplit(ready["origin"])
            need(ready["type"] == "http_ready" and parsed.hostname == "127.0.0.1"
                 and parsed.scheme == "http", "expected local HTTP origin")
            route = "/config/builder?" + urlencode({"session_dir": str(session)})
            client = build_opener(ProxyHandler({}))

            def request(path=route, body=None):
                query = Request(ready["origin"] + path, headers={
                    "Authorization": "Bearer " + token, "Content-Type": "application/json",
                }, data=None if body is None else json.dumps(body).encode())
                try:
                    with client.open(query, timeout=15) as response:
                        return json.load(response)
                except HTTPError as error:
                    reason = error.read().decode("utf-8", errors="replace")
                    raise RuntimeError(
                        f"HTTP {error.code}: " + reason.replace(token, "<fixture token>")
                    ) from None
            yield request
            request("/shutdown", {})
            need(proc.wait(timeout=15) == 0, "unclean server shutdown")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=4)
            proc.stdout.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("package", "core", "core-source", "reference", "storage"):
        parser.add_argument("--" + field, type=Path, required=True)
    a = parser.parse_args()
    manifest, worker = validate(a.package)
    with tempfile.TemporaryDirectory(prefix="proteus-geometry-register-") as tmp:
        work = Path(tmp)
        profile = tomllib.loads(
            (a.core_source / "examples/configs/proteus.one-component.example.toml").read_text()
        )
        profile.pop("instructions", None)
        need(profile["active_provider"] == "fake", "expected pinned synthetic model profile")
        profile["components"]["reference-agent"]["command"] = str(a.reference.resolve(strict=True))
        profile["components"]["session-storage"]["command"] = str(a.storage.resolve(strict=True))
        local_config = work / "config.json"
        local_config.write_text(json.dumps(profile))
        env = {name: str(work) for name in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                                            "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR")}
        env.update(PATH=os.defpath, LANG="C")
        command = [str(a.core.resolve(strict=True)), "--config", str(local_config), "--cwd", str(work)]
        seed = subprocess.run(command + ["--new-session", "geometry registration seed"], cwd=work,
                              env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=40)
        need(seed.returncode == 0 and "Fake final answer." in seed.stdout, seed.stderr)
        journal, = work.rglob("journal.jsonl")
        original_journal = journal.read_bytes()

        def check(snapshot, original):
            installed, = [item for item in snapshot["plugins"] if item["id"] == ID]
            need(installed["command"] == str(worker), "wrong executable registered")
            need([(e["slot"], e["id"]) for e in installed["exports"]] == [("tool", MODULE)],
                 "wrong registered export")
            for key in ("tools_enabled", "permission_mode", "model", "active_modules"):
                need(snapshot[key] == original[key], f"registration changed {key}")
            need(TOOL not in snapshot["tools_enabled"], "registration selected the tool")
            need(journal.read_bytes() == original_journal, "registration changed chat history")
        with server(command, env, work, journal.parent) as request:
            before = request()
            need(not any(p["id"] == ID for p in before["plugins"]), "not a fresh profile")
            install = {"id": ID, "command": [str(worker)], "exports": manifest["exports"]}
            after = request(body={"component_packages": [install]})
            check(after, before)
            profile_bytes = local_config.read_bytes()
            for rejected, cause in [
                (install, f"component already exists: {ID}"),
                ({**install, "exports": {"tool": ["*"]}}, "must name a concrete instance"),
            ]:
                try:
                    request(body={"component_packages": [rejected]})
                except RuntimeError as error:
                    need(str(error).startswith("HTTP 400: ") and cause in str(error), str(error))
                else:
                    raise RuntimeError(f"invalid registration accepted: {cause}")
                need(local_config.read_bytes() == profile_bytes, "rejection changed persisted profile")
                check(request(), before)
        with server(command, env, work, journal.parent) as request:
            check(request(), before)
    print(json.dumps({"core_package_registration": "passed", "cold_reopen": "passed",
                      "invalid_registrations_rejected": 2,
                      "package_sha256": manifest["sha256"], "tool_enabled": False,
                      "desktop_install": False, "tool_run_via_core": False}, sort_keys=True))


if __name__ == "__main__":
    main()
