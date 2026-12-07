"""Native cold verified-read gate, for the disposable installed E2d65 fixture only."""
import argparse
import contextlib
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import time
from urllib.parse import urlencode
from uuid import UUID

W = Path(__file__).resolve().parent.parent
E63 = W / "pr11e2e63-native/two-turns.py"
E63_SHA = "23063443d32cc927f3c83c9c08801971d7cbf527d8b97e87aba569dc5bdf7de9"
FIXTURE = "read-confirmed"
MARKER = "e2d65-fixture read-confirmed observer exited"
REFUSAL = "installed confirmed read preparation failed"
MAX_REPLY = 2 << 20
IDLE = {
    "status": "idle", "running_runs": 0, "running_run_ids": [],
    "pending_approvals": 0, "pending_user_inputs": 0,
}


def require(condition, error):
    if not condition:
        raise RuntimeError(error)


def load():
    with E63.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == E63_SHA,
                "E2d63 exact controller changed")
    spec = importlib.util.spec_from_file_location("e63", E63)
    e63 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e63)
    return e63, e63.load()


def request(port, token, route, data=None, *, status=200):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    try:
        conn.request("GET" if data is None else "POST", route,
                     None if data is None else json.dumps(data), headers)
        reply = conn.getresponse()
        body = reply.read(MAX_REPLY + 1)
        require(reply.status == status and len(body) <= MAX_REPLY,
                f"{route.split('?')[0]} returned HTTP {reply.status}, expected {status}")
        return json.loads(body)
    finally:
        conn.close()


def read_history(port, token, slot, sid):
    query = "/conversation?" + urlencode({"session_dir": str(slot)})
    got = request(port, token, query)
    require(got["source"]["session_id"] == sid, "selected GET changed exact UUID")
    return got["conversation"]["messages"]


def require_no_children(child, release):
    core = Path("/proc") / str(child.pid)
    require(child.poll() is None and (core / "exe").resolve(strict=True) == release / "proteus"
            and os.getsid(child.pid) == child.pid and os.getpgid(child.pid) == child.pid,
            "ready listener is not the pinned Core in its own process session")
    # Check all Core threads for descendants, plus session members. This is a
    # runtime observation, not the sole proof against a transient writer: the
    # typed read-only branch has no writer constructor or Run route.
    for task in (core / "task").iterdir():
        try:
            require(not (task / "children").read_text().strip(),
                    "a subprocess remains attached to the confirmed-read listener")
        except FileNotFoundError:
            pass  # a Core thread exited between enumeration and read
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal() or int(proc.name) == child.pid:
            continue
        try:
            require(os.getsid(int(proc.name)) != child.pid,
                    "the confirmed-read Core retained a process in its session")
        except ProcessLookupError:
            pass


def core_args(up, release, group):
    work, cfg, env, slot, sid = group
    command, env, token = up.prior.live_http(
        release / "proteus", cfg, work,
        dict(env, PATH=f"{release}/bin:/usr/bin:/bin"), slot, sid, FIXTURE)
    return command, env, token


@contextlib.contextmanager
def read_listener(up, release, group):
    command, env, token = core_args(up, release, group)
    work = group[0]
    s = up.s
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        core = subprocess.Popen(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=err, start_new_session=True)
        try:
            end = time.monotonic() + 20
            while (port := s["ready_port"](s["capture"](out))) is None:
                if core.poll() is not None or time.monotonic() >= end:
                    diagnostic = s["capture"](err)[-1400:].replace(token, "<token>")
                    raise RuntimeError("confirmed reader not ready: " + diagnostic)
                time.sleep(0.02)
            require(s["capture"](err).splitlines().count(MARKER) == 1,
                    "ready detected without one successfully waited reader proof")
            require_no_children(core, release)
            yield port, token
            require_no_children(core, release)
            require(s["capture"](err).splitlines().count(MARKER) == 1,
                    "more than one observed reader for the same listener")
        finally:
            s["reap_on_error"](core)
            up.d.reap_descendants()
            up.r.reaped(core.pid)


def prepare_history(e63, up, root, release, backend, reference):
    group, (journal, donor_sha), original = up.seed(root, release, backend, reference)
    work, cfg, _, slot, sid = group
    state = root / "runtime/state/session-cutover-v1"
    leaf = e63.leaf_for(root / "runtime", group)
    receiver = leaf / "receiver"
    control = slot.with_name(f".{slot.name}.storage-control.json")
    with e63.accept(up, release, group, "inspect", "anchored") as (port, token, core, workers):
        require(len(original) == 4 and read_history(port, token, slot, sid) == original,
                "authenticated receiving seed history changed")
        first = e63.durable(up, control, receiver, sid, 1)
        text = f"{backend}-e2d65-confirmed"
        e63.send(up, port, token, "/send", dict(id=text, text=text, session_dir=str(slot)))
        expected = read_history(port, token, slot, sid)
        up.prior.canned_append(original, expected, text)
        confirmed = e63.durable(up, control, receiver, sid, 2)
        require(confirmed[0]["predecessor"] == first[0]["current"]
                and confirmed[2][:1] == first[2],
                "confirmed terminal displaced earlier durable history")
        require(up.h.pair(core, release) == workers, "seed writer changed unexpectedly")
    owner = json.loads(confirmed[-1])["ownership"]["anchor"]["owner"]
    db = receiver / owner["receiver_scope"] / owner["receiver_log"] / "conversation.sqlite"
    require(db.is_file() and db.resolve(strict=True) == db, "wrong receiver path")
    files = {p: up.sha(p) for p in (cfg, slot / "session.json", journal)}
    require(files[journal] == donor_sha, "seed modified donor")
    return {
        "backend": backend, "group": group, "db": db, "snapshot": confirmed,
        "visible": expected, "receiver": receiver, "control": control,
        "files": files, "catalog": up.prior.sha_catalog(cfg),
        "custody": state, "leaf": leaf,
    }


def unchanged_stock(up, lane):
    _, cfg, _, _, _ = lane["group"]
    require(all(up.sha(p) == digest for p, digest in lane["files"].items())
            and up.prior.sha_catalog(cfg) == lane["catalog"]
            and lane["control"].read_bytes() == lane["snapshot"][-1]
            and {p.name for p in lane["custody"].iterdir()} == lane["custody_entries"],
            "read/refusal mutated donor, Control or exact saved catalog")


def unchanged(e63, up, lane):
    unchanged_stock(up, lane)
    sid = lane["group"][-1]
    require(e63.durable(up, lane["control"], lane["receiver"], sid, 2) == lane["snapshot"],
            "read/refusal mutated receiver head, journal or completed facts")


def check_http(up, release, lane):
    work, _, _, slot, sid = lane["group"]
    expected = lane["visible"]
    require(len(expected) == 6, "test oracle must contain the whole confirmed transcript")
    with read_listener(up, release, lane["group"]) as (port, token):
        source = "/conversation?" + urlencode({"session_dir": str(slot)})
        request(port, None, source, status=401)
        require(read_history(port, token, slot, sid) == expected,
                "cold GET returned a tail, duplicate, or unconfirmed history")
        resume = dict(id="read-confirmed", session_dir=str(slot), expected_session_id=sid)
        reply = request(port, token, "/resume", resume)
        require(reply.get("type") == "response" and reply.get("id") == resume["id"]
                and reply.get("ok") is True and reply.get("error") is None
                and reply["output"] == dict(session_dir=str(slot), workspace_path=str(work),
                                           activity=IDLE),
                "read-only /resume did not reattach the exact alias and workspace")
        wrong_id = str(UUID(int=UUID(sid).int ^ 1))
        wrong = request(port, token, "/resume",
                        dict(resume, id="wrong-id", expected_session_id=wrong_id))
        require(wrong.get("id") == "wrong-id" and wrong.get("ok") is False
                and wrong.get("output") is None
                and "no longer matches the selected session ID" in str(wrong.get("error")),
                "/resume accepted wrong UUID")
        wrong = request(port, token, "/resume",
                        dict(resume, id="wrong-alias", session_dir=str(slot.parent / "wrong")))
        require(wrong.get("id") == "wrong-alias" and wrong.get("ok") is False
                and wrong.get("output") is None,
                "/resume accepted wrong alias")
        send = dict(id="read-only-must-not-run", text="must refuse", session_dir=str(slot))
        for path in ("/send", "/send-async"):
            response = request(port, token, path, send, status=404)
            require(response == {"ok": False, "error": "unsupported migrated fixture route"},
                    f"{path} did not refuse at the read-only route gate")
        (row,) = request(port, token, "/sessions")
        require(row["session_id"] == sid and row["session_dir"] == str(slot)
                and row["workspace_path"] == str(work) and row["message_count"] == len(expected)
                and row["activity"] == IDLE and read_history(port, token, slot, sid) == expected,
                "read-only commit view, activity, or sole selected catalog changed after refusal")


def check_refusal(up, release, lane):
    cmd, env, token = core_args(up, release, lane["group"])
    bad = up.s["probe"]("confirmed receiver refusal", cmd, lane["group"][0], env)
    up.d.reap_descendants()
    stderr, stdout = bad["stderr"], bad["stdout"]
    require(bad["exit"] > 0 and not stdout.strip() and REFUSAL in stderr
            and MARKER not in stderr and "e2d56-fixture ordinary" not in stderr
            and "e2d56-fixture admitted" not in stderr,
            "expected fail-closed confirmed read before readiness: " +
            stderr[-1400:].replace(token, "<token>"))
    unchanged_stock(up, lane)


def backup(source, dest):
    with contextlib.closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old:
        with contextlib.closing(sqlite3.connect(dest)) as new:
            old.backup(new)
            # Make the independent valid snapshot a self-contained file.
            new.execute("PRAGMA journal_mode=DELETE")
            ((actual,),) = new.execute("SELECT session_id FROM conversation_head").fetchall()
    return actual


def negative_cases(up, release, lane, other):
    db = lane["db"]
    names = ("", "-shm", "-wal", "-journal")
    paths = [db.with_name(db.name + suffix) for suffix in names]
    # Move only this private fixture's four named files aside. Even a failed
    # run cannot modify the source of the valid wrong-UUID DB.
    with tempfile.TemporaryDirectory(dir=lane["group"][0]) as directory:
        vault = Path(directory)
        stashed = [p for p in paths if p.exists()]
        for p in stashed:
            p.rename(vault / p.name)
        try:
            check_refusal(up, release, lane)
            require(not any(p.exists() for p in paths), "refusal recreated missing receiver")
            foreign_uuid = backup(other["db"], db)
            require(foreign_uuid == other["group"][-1] != lane["group"][-1],
                    "wrong receiver control is not another valid synthetic conversation")
            wrong_bytes = up.sha(db)
            check_refusal(up, release, lane)
            require(up.sha(db) == wrong_bytes, "wrong receiver was rewritten")
        finally:
            for p in paths:
                p.unlink(missing_ok=True)
            for p in stashed:
                (vault / p.name).rename(p)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--disposable-native-read-confirmed", action="store_true", required=True)
    for kind in ("core", "worker"):
        p.add_argument(f"--{kind}-receipt", type=Path, required=True)
        p.add_argument(f"--{kind}-tree", required=True)
        p.add_argument(f"--{kind}-archive", type=Path)
    a = p.parse_args()
    e63, up = load()
    core = e63.build(up, a.core_receipt, "proteus", a.core_tree)
    worker = e63.build(up, a.worker_receipt, e63.WORKER, a.worker_tree)
    ref = up.h.pinned(W, *up.h.REFERENCE)
    require(shutil.disk_usage("/tmp").free > e63.FLOOR + (32 << 20) + core["bytes"] + worker["bytes"],
            "insufficient /tmp space for disposable installed binaries above 2 GiB floor")
    mask = os.umask(0o077)
    root = Path("/tmp") / ("proteus-e2d56-" + secrets.token_hex(8))
    try:
        root.mkdir(mode=0o700)
        try:
            home = root / "runtime"
            release = home / "releases/20261207T090000Z-1"
            (release / "bin").mkdir(parents=True)
            (home / "state/session-cutover-v1").mkdir(parents=True)
            (home / "current").symlink_to(release.relative_to(home))
            e63.install(up, core, a.core_archive, release / "proteus")
            e63.install(up, worker, a.worker_archive, release / "bin" / e63.WORKER)
            lanes = [prepare_history(e63, up, root, release, kind, ref) for kind in ("jsonl", "sqlite")]
            require(lanes[0]["group"][-1] != lanes[1]["group"][-1], "test reused a UUID")
            custody = {x["leaf"].name for x in lanes}
            results = []
            for index, lane in enumerate(lanes):
                lane["custody_entries"] = custody
                check_http(up, release, lane)
                unchanged(e63, up, lane)
                negative_cases(up, release, lane, lanes[1 - index])
                unchanged(e63, up, lane)
                # Positive again to ensure the two negative controls genuinely
                # preserved an independently reopenable, selected session.
                check_http(up, release, lane)
                unchanged(e63, up, lane)
                terminal = lane["snapshot"][0]
                results.append({
                    "backend": lane["backend"], "session_id": lane["group"][-1],
                    "confirmed_history_rows": len(lane["visible"]),
                    "history_sha256": hashlib.sha256(json.dumps(
                        lane["visible"], sort_keys=True, separators=(",", ":")
                    ).encode()).hexdigest(),
                    "durable_terminal_sha256": terminal["record_sha256"],
                    "confirmed_revision": terminal["current"],
                    "same_uuid_get_and_resume": True, "wrong_resume_refused": True,
                    "send_status": 404, "run_counts": 0, "children_while_listening": 0,
                    "one_shot_exit_marker": True, "missing_receiver_refused": True,
                    "different_receiver_refused": True, "donor_and_receiver_unchanged": True,
                })
            print(json.dumps({"results": results, "core_tree": core["tree"],
                              "core_sha256": core["sha256"], "worker_tree": worker["tree"],
                              "worker_sha256": worker["sha256"],
                              "fixture_only": True, "ordinary_default_changed": False,
                              "installed_sandbox_verified": False}, sort_keys=True))
        finally:
            shutil.rmtree(root)
    finally:
        os.umask(mask)


if __name__ == "__main__":
    main()
