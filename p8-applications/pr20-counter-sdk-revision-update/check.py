#!/usr/bin/env python3
"""Run the same stateful counter across two pinned SDK builds on one ordinary Core."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import select
import shutil
import subprocess
import tempfile
import tomllib
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

CORE_TREE = "a08def9163b5e82efbce95de0da8e745deb2f4c9"
MODULES_TREE = "43cb54a16c1235235746fcfd50d53aa9f24cce72"
PACKAGE = "proteus-example-stateful-counter"
OLD_SDK = "63f8571997f0b1525826fe1223a58b457f1d8218"
NEW_SDK = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
OLD_BINARY = "55e9272e7912d8dde5c17f7a579858dd27f30e8bedb3a3ce95f1273dd7a62503"
OLD_MANIFEST = "0374a236a80c4fbe688e6a8a6a3fa34976d00f465095ca94e0b62d7de27de0f5"
WORKFLOW_SHA = "f33541ee14afc14ad8e40d3f6ccb74134c988a091ae2de0135f4ee065e69da8b"
RUNTIME_SHA = "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
BINARY = "ba192077c19e5fa12a70655374a24a4bb982f9424068cda8b01347ac78db2270"
MANIFEST = "23eee76123d983878cd33f4b7860ca7ebf4b15796fb2a1a67bb698cb955a219f"
INPUTS = {
    "core": "3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "cd13bed8bcaf8cbdec33db9e7eff2f759e06009e539b926bb84129c329e4da10",
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def server(command, env, work, session):
    token = secrets.token_hex(24)
    args = command + ["--resume-session", str(session), "server", "http", "--host", "127.0.0.1",
                      "--port", "0", "--token", token, "--ready-stdout"]
    route = "/config/builder?" + urlencode({"session_dir": str(session)})
    client = build_opener(ProxyHandler({}))
    with tempfile.TemporaryFile(dir=work) as err, subprocess.Popen(
            args, env=env, cwd=work, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=err, text=True) as proc:
        try:
            check(select.select([proc.stdout], [], [], 15)[0], "HTTP readiness timed out")
            ready = json.loads(proc.stdout.readline())
            origin = urlsplit(ready["origin"])
            check(ready["type"] == "http_ready" and origin.scheme == "http"
                  and origin.hostname == "127.0.0.1", "expected local HTTP origin")

            def request(path=route, body=None):
                req = Request(ready["origin"] + path, headers={
                    "Authorization": "Bearer " + token,
                    "Content-Type": "application/json",
                }, data=None if body is None else json.dumps(body).encode())
                try:
                    with client.open(req, timeout=15) as response:
                        return response.status, json.load(response)
                except HTTPError as error:
                    return error.code, json.load(error)

            yield request
            check(request("/shutdown", {})[0] == 200, "graceful shutdown rejected")
            check(proc.wait(timeout=15) == 0, "unclean server shutdown")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("stage", "receipt", "old-stage", "old-stage-receipt", "core", "core-source", "reference", "storage", "scratch"):
        parser.add_argument("--" + field, type=Path, required=True)
    a = parser.parse_args()
    for name, known in INPUTS.items():
        path = getattr(a, name).resolve(strict=True)
        check(digest(path) == known, f"incorrect pinned executable: {name}")
        setattr(a, name, path)
    r = json.loads(a.receipt.read_text())
    check(r["package_id"] == PACKAGE, "incorrect author package")
    check((r["modules_tree"], r["manifest_sha256"], r["executable_sha256"])
          == (MODULES_TREE, MANIFEST, BINARY), "incorrect stage receipt")
    old = json.loads(a.old_stage_receipt.read_text())
    check((old["modules_packager_tree"], old["sdk_core"], old["manifest_sha256"], old["executable_sha256"])
          == (MODULES_TREE, OLD_SDK, OLD_MANIFEST, OLD_BINARY), "incorrect old staged native receipt")
    a.stage = a.stage.resolve(strict=True)
    a.old_stage = a.old_stage.resolve(strict=True)
    a.scratch = a.scratch.resolve(strict=True)
    check(a.stage != a.old_stage and OLD_BINARY != BINARY and OLD_SDK != NEW_SDK,
          "this must exercise two distinct SDK artifacts")
    check(shutil.disk_usage(a.scratch).free >= (2 << 30) + (72 << 20)
          and shutil.disk_usage("/tmp").free >= (2 << 30), "insufficient free space for isolated test")
    base = subprocess.check_output([
        "git", "-C", str(a.core_source), "show",
        CORE_TREE + ":examples/configs/proteus.one-component.example.toml",
    ])
    with tempfile.TemporaryDirectory(prefix="proteus-author-package-", dir=a.scratch) as temp:
        work = Path(temp)
        parked, install = work / "parked", work / "relocated"
        # Copy only the pinned metadata and executable; do not read unrelated package data.
        manifest_path = Path("share/modules") / PACKAGE / "module.json"
        check(manifest_path.is_relative_to("share/modules") and ".." not in manifest_path.parts,
              "invalid manifest location")
        original_manifest = a.old_stage / manifest_path
        check(digest(original_manifest) == OLD_MANIFEST, "incorrect staged manifest bytes")
        manifest = json.loads(original_manifest.read_text())
        command, *rest = manifest["command"]
        executable_path = Path(command)
        check(not executable_path.is_absolute() and executable_path.is_relative_to("bin")
              and ".." not in executable_path.parts and not rest, "not a relative executable")
        original_worker = a.old_stage / executable_path
        check(digest(original_worker) == manifest["sha256"] == OLD_BINARY, "incorrect staged executable")
        for rel in (manifest_path, executable_path):
            out = parked / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a.old_stage / rel, out)
        parked.rename(install)
        check(not parked.exists(), "did not relocate")
        worker = install / executable_path
        check(digest(install / manifest_path) == OLD_MANIFEST and digest(worker) == OLD_BINARY,
              "relocated artifact changed")

        profile = tomllib.loads(base.decode())
        profile.pop("instructions", None)
        profile["components"]["reference-agent"]["command"] = str(a.reference)
        profile["components"]["session-storage"]["command"] = str(a.storage)
        helper = subprocess.check_output([
            "git", "-C", str(a.core_source), "show",
            CORE_TREE + ":examples/modules/component_runtime.py",
        ])
        check(hashlib.sha256(helper).hexdigest() == RUNTIME_SHA, "wrong pinned workflow SDK helper")
        fixture = Path(__file__).resolve().with_name("fixture-workflow.py")
        check(digest(fixture) == WORKFLOW_SHA, "wrong pinned deterministic workflow")
        fixture_dir = work / "workflow"
        fixture_dir.mkdir()
        (fixture_dir / "component_runtime.py").write_bytes(helper)
        workflow = fixture_dir / fixture.name
        shutil.copy2(fixture, workflow)
        profile["components"]["author-ledger-fixture"] = {
            "command": "python3", "args": ["-B", str(workflow)],
            "exports": {"workflow": {"state_fixture": {}}},
        }
        config = work / "profile.json"
        config.write_text(json.dumps(profile))
        env = {key: str(work) for key in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                                         "XDG_DATA_HOME", "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME")}
        env.update(PATH=os.defpath, LANG="C")
        cli = [str(a.core), "--config", str(config), "--cwd", str(work)]
        seed = subprocess.run(cli + ["--new-session", "synthetic registration seed"], cwd=work,
                              env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              timeout=25)
        check(seed.returncode == 0 and "Fake final answer." in seed.stdout,
              "synthetic seed session failed")
        journal, = work.rglob("journal.jsonl")
        initial = journal.read_bytes()
        payload = {"id": manifest["id"], "command": [str(worker)], "exports": manifest["exports"]}
        expected_exports = sorted((slot, item) for slot, ids in manifest["exports"].items() for item in ids)

        def accepted(status, snapshot, before):
            check(status == 200, f"registration/reopen returned HTTP {status}")
            item, = [entry for entry in snapshot["plugins"] if entry["id"] == manifest["id"]]
            check(item["command"] == str(worker), "wrong installed executable registered")
            check(sorted((e["slot"], e["id"]) for e in item["exports"]) == expected_exports,
                  "wrong installed export registered")
            for key in ("tools_enabled", "permission_mode", "model", "active_modules"):
                check(snapshot[key] == before[key], f"registration changed {key}")
            persisted = config.read_text()
            check(str(a.stage) not in persisted and str(a.old_stage) not in persisted and str(parked) not in persisted,
                  "persisted profile retains a source path")
            check(journal.read_bytes() == initial, "registration changed chat history")

        with server(cli, env, work, journal.parent) as request:
            status, before = request()
            check(status == 200 and not any(p["id"] == manifest["id"] for p in before["plugins"]),
                  "not a fresh profile")
            pristine = config.read_bytes()
            status, error = request(body={"component_packages": [payload]})
            check(status == 400 and "strict initialization" in error.get("error", ""),
                  "missing required owner did not fail during initialization")
            status, rejected = request()
            check(status == 200 and rejected == before and config.read_bytes() == pristine
                  and journal.read_bytes() == initial, "failed registration mutated state")
            payload["initial_config"] = {"tool": {manifest["exports"]["tool"][0]: {"owner": "alpha"}}}
            status, after = request(body={"component_packages": [payload]})
            accepted(status, after, before)
            saved = config.read_bytes()

        with server(cli, env, work, journal.parent) as request:
            status, after = request()
            accepted(status, after, before)
            check(config.read_bytes() == saved, "fresh Core process rewrote configuration")
            original_component = json.loads(config.read_bytes())["components"][manifest["id"]]
            available = {tool["name"]: tool for tool in after["tools"]}
            expected_owner = {"component_id": manifest["id"], "module_id": manifest["exports"]["tool"][0]}
            for name in ("counter_read", "counter_bump"):
                check(name in available and available[name]["owner"] == expected_owner
                      and not available[name]["enabled"] and not available[name]["registered"],
                      f"counter tool did not begin as present and inactive: {name}")
            status, selected = request(body={
                "modules": {"workflow": "state_fixture"},
                "tools_enabled": ["counter_read", "counter_bump"],
                "hooks": [],
            })
            check(status == 200, f"explicit builder selection failed: {selected!r}")
            check(sorted(selected["tools_enabled"]) == ["counter_bump", "counter_read"],
                  "builder did not select exactly two counter tools")
            state = json.loads(config.read_bytes())
            check(state["components"][manifest["id"]] == original_component
                  and state["modules"]["workflow"] == "state_fixture",
                  "selection changed the registered package descriptor")
            check(journal.read_bytes() == initial, "selection changed previous chat history")
        selected_profile = config.read_bytes()

        def run_task(text, expected):
            proc = subprocess.run(cli + ["--new-session", text], cwd=work, env=env,
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25)
            check(proc.returncode == 0,
                  f"deterministic task failed: {proc.stdout[-500:]} {proc.stderr[-1000:]}")
            values = [json.loads(line.removeprefix("COUNTER ")) for line in proc.stdout.splitlines()
                      if line.startswith("COUNTER ")]
            check(values and all(value == expected for value in values), f"unexpected counter response: {values!r}")
            check(config.read_bytes() == selected_profile, "invocation rewrote the builder profile")
            return proc.returncode

        db = work / "counter-v1.sqlite"
        check(not db.exists(), "synthetic state is not fresh")
        write_rc = run_task("apply first synthetic change", {"revision": 1, "value": 5})
        check(db.is_file(), "SQLite state not persisted in isolated workspace")
        def inspect_receipt():
            with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
                row, = conn.execute("SELECT owner, revision, val FROM state WHERE singleton=1")
                check(row == ("alpha", 1, 5), "wrong persisted SQLite state")
                check(conn.execute("PRAGMA user_version").fetchone() == (1,)
                      and conn.execute("PRAGMA application_id").fetchone() == (0x50435431,),
                      "the expected existing SQLite format was not retained")
                receipt, = conn.execute("SELECT op, expected, delta, value FROM receipts")
                check(receipt == ("0" * 31 + "1", 0, 5, 5), "wrong durable operation receipt")
                return receipt

        old_receipt = inspect_receipt()
        before_read = digest(db)
        # The newer SDK worker was staged in the independent P19 native proof.
        # The alias update contract preserves the basename and concrete exports.
        v2_root = work / "relocated-v2"
        for rel in (manifest_path, executable_path):
            target = v2_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a.stage / rel, target)
        target_manifest = v2_root / manifest_path
        new_worker = v2_root / executable_path
        check(digest(target_manifest) == MANIFEST and digest(new_worker) == BINARY,
              "new SDK package differs from independently pinned input")
        next_manifest = json.loads(target_manifest.read_text())
        check(next_manifest == {**manifest, "sha256": BINARY},
              "cross-revision inputs changed package metadata besides the ELF digest")
        expected_elsewhere = work / "unrelated-file"
        expected_elsewhere.write_bytes(b"synthetic canonical path mismatch, never executed")
        committed = json.loads(selected_profile)
        with server(cli, env, work, journal.parent) as request:
            rc, before_replace = request()
            check(rc == 200, "cannot read current profile for relocation")
            current, = [x for x in before_replace["plugins"] if x["id"] == manifest["id"]]
            check(current["command"] == str(worker), "unexpected prior alias")
            for old_command, physical, match in [
                (new_worker, worker, "component command changed since package selection"),
                (worker, expected_elsewhere, "component executable changed since package selection"),
            ]:
                body = {"component_packages": [{
                    "id": next_manifest["id"], "command": [str(new_worker)],
                    "exports": next_manifest["exports"],
                    "replace": [{"id": current["id"], "command": str(old_command),
                                 "expected_executable": str(physical)}],
                }]}
                rc, rejected = request(body=body)
                check(rc == 400 and match in rejected.get("error", ""),
                      "relocation did not reject the wrong prior alias")
                check(request() == (200, before_replace)
                      and config.read_bytes() == selected_profile and journal.read_bytes() == initial
                      and digest(db) == before_read, "rejected relocation changed synthetic state")

            rc, after_replace = request(body={"component_packages": [{
                "id": next_manifest["id"], "command": [str(new_worker)],
                "exports": next_manifest["exports"],
                "replace": [{"id": current["id"], "command": current["command"],
                             "expected_executable": str(worker)}],
            }]})
            check(rc == 200, f"ordinary relocation request returned HTTP {rc}")
            next_alias, = [x for x in after_replace["plugins"] if x["id"] == manifest["id"]]
            check(next_alias == {**current, "command": str(new_worker)},
                  "relocation changed unrelated alias metadata")
            for key in ("tools_enabled", "permission_mode", "model", "active_modules", "module_config"):
                check(after_replace[key] == before_replace[key], f"relocation changed {key}")
            committed["components"][current["id"]]["command"] = str(new_worker)
            check(json.loads(config.read_bytes()) == committed, "relocation changed other persisted values")
            check(journal.read_bytes() == initial and digest(db) == before_read,
                  "successful relocation changed existing history or counter state")
        selected_profile = config.read_bytes()
        hidden = worker.with_name(worker.name + ".hidden")
        worker.rename(hidden)
        check(not worker.exists(), "did not hide the original private staged copy")
        read_rc = run_task("read synthetic counter", {"revision": 1, "value": 5})
        check(digest(db) == before_read and journal.read_bytes() == initial,
              "fresh-process read changed the counter database or prior journal")

        retry_rc = run_task("apply first synthetic change", {"revision": 1, "value": 5})
        check(inspect_receipt() == old_receipt and digest(db) == before_read,
              "newer worker's exact retry changed the stored operation receipt or state")
        check(journal.read_bytes() == initial,
              "newer retry unexpectedly changed the original seed chat")
        check(shutil.disk_usage(a.scratch).free >= (2 << 30)
              and shutil.disk_usage("/tmp").free >= (2 << 30), "disk floor after validation")

    print(json.dumps({
        "result": "pass", "core_tree": CORE_TREE, "modules_packager_tree": MODULES_TREE,
        "executables_sha256": INPUTS, "old_sdk": OLD_SDK, "new_sdk": NEW_SDK,
        "tool_contract": "v7", "package_version_both": "0.1.0",
        "old_staged_manifest": OLD_MANIFEST, "old_staged_binary": OLD_BINARY,
        "new_staged_manifest": MANIFEST, "new_staged_binary": BINARY,
        "relocated": True, "http_registration": True, "new_core_process_reopen": True,
        "missing_owner_rejected_without_profile_mutation": True, "original_seed_journal_unchanged": True,
        "tool_run": True, "desktop": False, "selected_tools": ["counter_read", "counter_bump"],
        "write_core_exit": write_rc, "cold_read_core_exit": read_rc,
        "result_after_write_and_cold_read": {"revision": 1, "value": 5},
        "db_read_preserves_bytes": True, "sdk_revision_relocation_updated": True,
        "exact_retry_new_process_exit": retry_rc, "durable_receipt_count_after_retry": 1,
        "retry_preserved_sqlite_bytes": True, "sqlite_schema_version": 1,
        "stale_prior_command_http": 400, "wrong_old_executable_http": 400,
        "failed_update_state_preserved": True, "old_stage_hidden_during_cold_read": True,
        "workflow_sha256": WORKFLOW_SHA, "runtime_helper_sha256": RUNTIME_SHA,
    }, indent=2))


if __name__ == "__main__":
    main()
