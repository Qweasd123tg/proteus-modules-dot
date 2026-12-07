"""A/B ordinary authenticated loopback builder; isolated synthetic profiles only."""
import argparse
from contextlib import contextmanager
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import subprocess
import tempfile
import tomllib
from urllib.parse import urlencode, urlsplit

OLD_TREE = "1c938bd2da38d3995ad31fe9306df8b72bbe460b"
NEW_TREE = "b657aa95ab8ef9e92f8a7f65aa19925a17960733"
OLD_SHA = "dfb18848808f2bd19347c79bc935483134cd9b7b79458b0490ba9f5dac158c37"
NEW_SHA = "ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52"
REF_SHA = "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"
STORAGE_SHA = "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06"
TEMPLATE_SHA = "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9"
KEY = "max_search_results"
SCOPE = "module_config.context"
REJECTION = SCOPE + " cannot remove inherited settings"
FLOOR = 2 << 30
MAX_SCRATCH = 30 << 20


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_file(path, expected, label):
    path = path.resolve(strict=True)
    require(path.is_file() and digest(path) == expected, f"{label}: wrong file SHA-256")
    return path


def process_space(scratch):
    return min(shutil.disk_usage(scratch).free, shutil.disk_usage(tempfile.gettempdir()).free)


def local_module(profile):
    # Used only when saving was accepted. Rejection must preserve raw bytes.
    text = profile.read_text()
    source = (json.loads if profile.suffix == ".json" else tomllib.loads)(text)
    require(source["include"] == "base.json", "profile stopped including its author source")
    return source["module_config"]["context"]["simple"]


def module(snapshot):
    return snapshot["module_config"]["context"]["simple"]


@contextmanager
def serve(command, env, work, session):
    token = secrets.token_hex(24)
    argv = command + [
        "--resume-session", str(session), "server", "http", "--host", "127.0.0.1",
        "--port", "0", "--token", token, "--ready-stdout",
    ]
    routes = "/config/builder?" + urlencode({"session_dir": str(session)})
    with tempfile.TemporaryFile(dir=work) as log, subprocess.Popen(
        argv, env=env, cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=log, text=True,
    ) as process:
        try:
            require(bool(select.select([process.stdout], [], [], 20)[0]), "HTTP startup timed out")
            ready = json.loads(process.stdout.readline())
            origin = urlsplit(ready["origin"])
            require(
                ready["type"] == "http_ready"
                and origin.scheme == "http"
                and origin.hostname == "127.0.0.1"
                and origin.port
                and origin.netloc == f"127.0.0.1:{origin.port}"
                and not (origin.path not in ("", "/") or origin.query or origin.fragment),
                "unexpected readiness origin",
            )

            def request(body=None, path=routes):
                payload = None if body is None else json.dumps(body)
                connection = HTTPConnection("127.0.0.1", origin.port, timeout=20)
                try:
                    connection.request(
                        "GET" if body is None else "POST",
                        path,
                        body=payload,
                        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                    )
                    response = connection.getresponse()
                    data = response.read(8 << 20)
                    require(len(data) < (8 << 20), "response exceeds small witness limit")
                    return response.status, json.loads(data)
                finally:
                    connection.close()

            yield process.pid, request
            require(request({}, "/shutdown")[0] == 200, "server refused graceful shutdown")
            require(process.wait(timeout=20) == 0, "server did not exit cleanly")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=4)


def verify_case(a, build, cli, fmt, scenario):
    inherited = scenario != "local_drop"
    with tempfile.TemporaryDirectory(dir=a.scratch, prefix="synthetic-") as d:
        work = Path(d)
        parent = work / "base.json"
        profile = work / f"profile.{fmt}"
        base = tomllib.loads(a.template.read_text())
        base.pop("instructions", None)
        base["components"]["reference-agent"]["command"] = str(a.reference)
        base["components"]["session-storage"]["command"] = str(a.storage)
        immutable_siblings = dict(base["module_config"]["context"]["simple"])
        require(immutable_siblings.pop(KEY) == 5, "fixture lost inherited numeric key")
        if not inherited:
            del base["module_config"]["context"]["simple"][KEY]
        parent.write_text(json.dumps(base))
        if fmt == "json":
            source = {"include": "base.json"}
            if not inherited:
                source["module_config"] = {"context": {"simple": {KEY: 5}}}
            profile.write_text(json.dumps(source))
        else:
            source = 'include = "base.json"\n'
            if not inherited:
                source += f"[module_config.context.simple]\n{KEY} = 5\n"
            profile.write_text(source)
        parent_before = digest(parent)
        child_before = digest(profile)
        env = dict.fromkeys(
            ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME"),
            str(work),
        )
        env.update(PATH=os.defpath, LANG="C")
        command = [str(cli), "--config", str(profile), "--cwd", str(work)]
        seed = subprocess.run(
            command + ["--new-session", "synthetic cache-witness seed"],
            cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
        )
        require(seed.returncode == 0 and "Fake final answer." in seed.stdout, "synthetic seed failed")
        journal, = work.rglob("journal.jsonl")
        journal_before = digest(journal)
        attempt = {**immutable_siblings}
        if scenario == "inherited_override":
            attempt[KEY] = 7
        should_reject = build == "new" and scenario == "inherited_drop"
        label = f"{build}/{fmt}/{scenario}"
        with serve(command, env, work, journal.parent) as (writer_pid, request):
            status, before = request()
            require(status == 200 and module(before) == {**immutable_siblings, KEY: 5}, f"{label}: wrong initial value")
            status, reply = request({"module_config": {"context": {"simple": attempt}}})
            live_status, live = request()
            require(live_status == 200, f"{label}: live GET failed")
            if should_reject:
                require(status == 400 and REJECTION in reply.get("error", ""), f"{label}: missing explicit inheritance rejection, got {status}")
                require(live == before, f"{label}: rejection mutated live builder")
                require(digest(profile) == child_before, f"{label}: rejection mutated child profile")
                physical = None
            else:
                require(status == 200 and module(reply) == attempt, f"{label}: save/publish mismatch, got {status}")
                require(module(live) == attempt, f"{label}: live GET disagrees with successful save")
                require(digest(profile) != child_before, f"{label}: accepted edit never reached disk")
                physical = local_module(profile)
                require(physical == attempt, f"{label}: physical child disagrees with successful save")
            require(digest(parent) == parent_before, f"{label}: builder mutated include source")
            require(digest(journal) == journal_before, f"{label}: save touched warm journal")
        with serve(command, env, work, journal.parent) as (reader_pid, request):
            cold_status, reopened = request()
            require(reader_pid != writer_pid and cold_status == 200, f"{label}: cold GET did not run in a fresh Core process")
            cold = module(reopened)
        expected_cold = module(before) if scenario == "inherited_drop" else attempt
        require(cold == expected_cold, f"{label}: wrong actual fresh-process value, got {cold!r}")
        require(digest(parent) == parent_before, f"{label}: parent changed across restart")
        require(digest(journal) == journal_before, f"{label}: journal changed across restart")
        if should_reject:
            require(digest(profile) == child_before, f"{label}: rejected child no longer byte-identical")
        scratch_bytes = sum(p.stat().st_size for p in work.rglob("*") if p.is_file())
        require(scratch_bytes < MAX_SCRATCH and process_space(a.scratch) >= FLOOR, "scratch budget exceeded")
        return {
            "build": build,
            "format": fmt,
            "scenario": scenario,
            "initial": module(before),
            "attempt": attempt,
            "save_status": status,
            "rejection": reply.get("error") if should_reject else None,
            "live": module(live),
            "physical_child_simple": physical,
            "child_unchanged": digest(profile) == child_before,
            "cold_status": cold_status,
            "cold": cold,
            "fresh_process": True,
            "parent_unchanged": True,
            "journal_unchanged": True,
        }


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-cli", type=Path, required=True)
    parser.add_argument("--new-cli", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--storage", type=Path, required=True)
    parser.add_argument("--template", type=Path, default=here / "fixture.toml")
    parser.add_argument("--scratch", type=Path, default=here)
    a = parser.parse_args()
    a.scratch = a.scratch.resolve(strict=True)
    require(process_space(a.scratch) >= FLOOR, "need at least 2 GiB free in scratch and temp")
    for attr, sha in [
        ("old_cli", OLD_SHA),
        ("new_cli", NEW_SHA),
        ("reference", REF_SHA),
        ("storage", STORAGE_SHA),
        ("template", TEMPLATE_SHA),
    ]:
        setattr(a, attr, checked_file(getattr(a, attr), sha, attr))
    result = {
        "old_tree": OLD_TREE,
        "new_tree": NEW_TREE,
        "old_sha256": OLD_SHA,
        "new_sha256": NEW_SHA,
        "reference_sha256": REF_SHA,
        "storage_sha256": STORAGE_SHA,
        "fixture_sha256": TEMPLATE_SHA,
        "cases": [],
    }
    for build, cli in [("old", a.old_cli), ("new", a.new_cli)]:
        for fmt in ["json", "toml"]:
            for scenario in ["inherited_drop", "inherited_override", "local_drop"]:
                result["cases"].append(verify_case(a, build, cli, fmt, scenario))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
