"""Cold exact read from a nonfixture Core and Worker; disposable sessions only."""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlencode
from uuid import UUID

W = Path(__file__).resolve().parent.parent
E65 = W / "pr11e2e65-native/read-confirmed.py"
E65_SHA = "8df908b516417cca9725e70f3525e6fa29e09981d43b8d00f55fbbdc57d80b30"
SEED = W / "pr11e2e65-build"
SEED_BUILDS = (
    ("core", "proteus", "428033bfb2f1978811d4bdcc5c5a249198d7fb65",
     "41dbcbc715cc42d758f8e26ad09563d96c4aa48030806812b5a8eae667a28123"),
    ("modules", "proteus-session-storage-module", "d4208992d4efcbee7f935faac3b03af29bff5df8",
     "4fea9008663f1a6eda529ba94c5498b258ae18dcd5405cc309316ecb8143fb37"),
)
CORE_FEATURES = {
    "private-conversation", "private-installed-diagnosis", "private-installed-worker-pin",
    "private-pinned-installed-reader",
}
WORKER_FEATURES = {
    "private-conversation", "private-installed-worker", "private-owner-resolution",
    "private-record-store", "private-selected-worker",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def helpers():
    require(sha(E65) == E65_SHA, "the exact E2d65 setup/oracle helper changed")
    spec = importlib.util.spec_from_file_location("e65", E65)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    e63, up = mod.load()
    return mod, e63, up


def read_receipt(path, tree, binary, features):
    info = json.loads(path.read_text())
    require(re.fullmatch(r"[a-f0-9]{40}", tree) and info["tree"] == tree
            and info["binary"] == Path(info["path"]).name == binary
            and info["profile"]["test"] is False and set(info["features"]) == features
            and type(info["bytes"]) is int and 0 < info["bytes"] < (1 << 29)
            and re.fullmatch(r"[a-f0-9]{64}", info["sha256"]),
            "nonfixture native receipt or exact tree/features mismatch")
    return info


def candidate(a, worker_name):
    core = read_receipt(a.core_receipt, a.core_tree, "proteus", CORE_FEATURES)
    worker = read_receipt(a.worker_receipt, a.worker_tree, worker_name, WORKER_FEATURES)
    require(core["manufacturing_inputs"]["worker_input_sha256"] == sha(a.worker_pin)
            and core["manufacturing_inputs"]["descriptor_input_sha256"] == sha(a.descriptor),
            "Core receipt did not consume these exact build inputs")
    require(json.loads(a.worker_pin.read_text()) == {
        "role": worker_name, "sha256": worker["sha256"], "bytes": worker["bytes"],
    }, "build-time worker pin does not match executable receipt")
    return core, worker


@contextlib.contextmanager
def isolated_root():
    # Both seed binaries require this exact /tmp child shape and an
    # alphanumeric suffix; tempfile's generated suffix may contain "_".
    root = Path("/tmp") / ("proteus-e2d56-" + secrets.token_hex(8))
    root.mkdir(mode=0o700)
    try:
        yield root
    finally:
        shutil.rmtree(root)


def install_pair(e63, up, home, stamp, pair, archives):
    release = home / "releases" / stamp
    (release / "bin").mkdir(parents=True)
    for receipt, archive, path in zip(
            pair, archives, (release / "proteus", release / "bin" / e63.WORKER), strict=True):
        e63.install(up, receipt, archive, path)
    new = home / "next"
    new.symlink_to(release.relative_to(home))
    new.replace(home / "current")
    require((home / "current").resolve(strict=True) == release, "wrong staged release")
    return release


def args_for(release, group, *, sid=None):
    work, cfg, env, slot, old_sid = group
    token = secrets.token_hex(32)
    allowed_env = {k: v for k, v in env.items() if not k.startswith("PROTEUS_")}
    allowed_env["PATH"] = f"{release}/bin:/usr/bin:/bin"
    command = [
        str(release / "proteus"), "--config", str(cfg), "--cwd", str(work),
        "--resume-session", str(slot), "--expect-session-id", old_sid if sid is None else sid,
        "--read-confirmed-only", "server", "http", "--host", "127.0.0.1", "--port", "0",
        "--token", token, "--ready-stdout",
    ]
    return command, allowed_env, token


@contextlib.contextmanager
def listener(e65, up, release, group):
    command, env, token = args_for(release, group)
    work = group[0]
    s = up.s
    with tempfile.TemporaryFile(dir=work) as out, tempfile.TemporaryFile(dir=work) as err:
        child = subprocess.Popen(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        try:
            until = time.monotonic() + 20
            while (port := s["ready_port"](s["capture"](out))) is None:
                if child.poll() is not None or time.monotonic() >= until:
                    detail = s["capture"](err)[-1400:].replace(token, "<token>")
                    raise RuntimeError(f"nonfixture confirmed reader not ready: {detail}")
                time.sleep(0.02)
            e65.require_no_children(child, release)
            yield port, token
            e65.require_no_children(child, release)
            require("e2d56-fixture" not in s["capture"](err)
                    and "e2d65-fixture" not in s["capture"](err),
                    "nonfixture read fell through a synthetic implementation")
        finally:
            s["reap_on_error"](child)
            up.d.reap_descendants()
            up.r.reaped(child.pid)


def check_listener(e65, up, release, lane):
    work, _, _, slot, sid = lane["group"]
    expected = lane["visible"]
    bootstrap = {"session_dir": str(slot), "cwd": str(work)}
    conversation = "/conversation?" + urlencode({"session_dir": str(slot)})
    require(len(expected) == 6, "fixture must have the complete confirmed transcript")
    with listener(e65, up, release, lane["group"]) as (port, token):
        e65.request(port, None, conversation, status=401)
        require(e65.request(port, token, "/bootstrap") == bootstrap,
                "bootstrap did not choose the saved alias and workspace")
        require(e65.read_history(port, token, slot, sid) == expected,
                "listener did not return the entire confirmed transcript and UUID")
        resume = dict(id="exact-read-only", session_dir=str(slot), expected_session_id=sid)
        accepted = e65.request(port, token, "/resume", resume)
        require(accepted.get("id") == resume["id"] and accepted.get("ok") is True
                and accepted.get("output") == dict(
                    session_dir=str(slot), workspace_path=str(work), activity=e65.IDLE),
                "exact resume did not reattach this read-only saved session")
        refused = e65.request(port, token, "/resume", dict(
            resume, id="other-id", expected_session_id=str(UUID(int=UUID(sid).int ^ 1))))
        require(refused.get("id") == "other-id" and refused.get("ok") is False,
                "reader reattached a different UUID")
        refused = e65.request(port, token, "/resume", dict(
            resume, id="other-alias", session_dir=str(slot.parent / "wrong")))
        require(refused.get("id") == "other-alias" and refused.get("ok") is False,
                "reader reattached a different saved alias")
        for route in ("/send", "/send-async"):
            body = dict(id="no-write", text="the reader must refuse", session_dir=str(slot))
            response = e65.request(port, token, route, body, status=404)
            require(response.get("ok") is False, "send was not refused by the read-only route")
        (row,) = e65.request(port, token, "/sessions")
        require(row["session_id"] == sid and row["session_dir"] == str(slot)
                and row["workspace_path"] == str(work) and row["message_count"] == len(expected)
                and row["activity"] == e65.IDLE
                and e65.request(port, token, "/bootstrap") == bootstrap
                and e65.read_history(port, token, slot, sid) == expected,
                "reader health or immutable transcript changed after the refusal")


def check_startup_refusal(up, release, group, label, *, sid=None, diagnostic=None):
    command, env, token = args_for(release, group, sid=sid)
    r = up.s["probe"](label, command, group[0], env)
    up.d.reap_descendants()
    require(r["exit"] > 0 and not r["stdout"].strip() and r["stderr"].strip()
            and (diagnostic is None or diagnostic in r["stderr"]),
            f"{label}: expected startup refusal before HTTP ready: "
            + r["stderr"][-1000:].replace(token, "<token>"))


@contextlib.contextmanager
def mismatched_worker_copy(path, info):
    # Only touch the already copied ELF under this test's private release.
    # Change one byte of its ELF magic without changing the size; no build or
    # executable used by another run is touched, and we never run it directly.
    require(path.stat().st_size == info["bytes"] and sha(path) == info["sha256"],
            "the disposable worker did not match its receipt before mutation")
    with path.open("r+b") as f:
        require(f.read(4) == b"\x7fELF", "expected the exact Linux Worker ELF")
        f.seek(0)
        f.write(b"\0")
    try:
        require(path.stat().st_size == info["bytes"], "fingerprint control changed worker size")
        yield
    finally:
        with path.open("r+b") as f:
            f.write(b"\x7f")
        require(sha(path) == info["sha256"], "unable to restore the disposable worker")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--disposable-native-pinned-read", action="store_true", required=True)
    p.add_argument("--worker-pin", type=Path, required=True)
    p.add_argument("--descriptor", type=Path, required=True)
    for kind in ("core", "worker"):
        p.add_argument(f"--{kind}-tree", required=True)
        p.add_argument(f"--{kind}-receipt", type=Path, required=True)
        p.add_argument(f"--{kind}-archive", type=Path)
    a = p.parse_args()
    e65, e63, up = helpers()
    core, worker = candidate(a, e63.WORKER)
    descriptor = json.loads(a.descriptor.read_text())
    require(descriptor["component_id"] == "e2d56-storage",
            "approved descriptor is not the pinned seed profile component")
    seed = []
    for lane, binary, tree, digest in SEED_BUILDS:
        path = SEED / (lane + ".json")
        require(sha(path) == digest, "synthetic seeding receipt changed")
        seed.append(e63.build(up, path, binary, tree))
    reference = up.h.pinned(W, *up.h.REFERENCE)
    require(shutil.disk_usage("/tmp").free >
            e63.FLOOR + (32 << 20) + max(sum(b["bytes"] for b in seed), core["bytes"] + worker["bytes"]),
            "insufficient /tmp space above the native lane's 2 GiB floor")
    results = []
    mask = os.umask(0o077)
    try:
        with isolated_root() as root:
            home = root / "runtime"
            (home / "state/session-cutover-v1").mkdir(parents=True)
            old = install_pair(e63, up, home, "20261207T090000Z-1", seed,
                               [SEED / (lane + ".elf.zst") for lane, *_ in SEED_BUILDS])
            lanes = [e65.prepare_history(e63, up, root, old, kind, reference)
                     for kind in ("jsonl", "sqlite")]
            require(len({x["group"][-1] for x in lanes}) == 2, "fixture reused a UUID")
            for lane in lanes:
                loaded = json.loads(lane["group"][1].read_text())
                require(loaded["components"][descriptor["component_id"]] == descriptor["component"],
                        "approved descriptor differs from the unchanged synthetic profile")
                publication = lane["leaf"] / "custody/prepared-selection-v1.json"
                lane["files"][publication] = sha(publication)
            custody = {x["leaf"].name for x in lanes}
            # All seed processes and their descendants have exited. Replace
            # only our copied release, never archives or stand build inputs.
            up.d.reap_descendants()
            shutil.rmtree(old)
            require(shutil.disk_usage("/tmp").free >
                    e63.FLOOR + (16 << 20) + core["bytes"] + worker["bytes"],
                    "insufficient /tmp space after isolated donor setup")
            release = install_pair(e63, up, home, "20261207T090100Z-2", (core, worker),
                                   (a.core_archive, a.worker_archive))
            for lane in lanes:
                lane["custody_entries"] = custody
                check_listener(e65, up, release, lane)
                e65.unchanged(e63, up, lane)
                check_startup_refusal(up, release, lane["group"], "wrong startup UUID",
                                       sid=str(UUID(int=UUID(lane["group"][-1]).int ^ 1)))
                e65.unchanged(e63, up, lane)
            bundled = release / "bin" / e63.WORKER
            hidden = bundled.with_name(bundled.name + ".out-of-bundle")
            bundled.rename(hidden)
            try:
                for lane in lanes:
                    check_startup_refusal(up, release, lane["group"], "missing bundled worker")
                    require(not bundled.exists(), "reader recreated its executable")
                    e65.unchanged(e63, up, lane)
            finally:
                hidden.rename(bundled)
            with mismatched_worker_copy(bundled, worker):
                for lane in lanes:
                    check_startup_refusal(
                        up, release, lane["group"], "same-size mismatched bundled worker",
                        diagnostic="bundled storage worker bytes differ from the approved package")
                    e65.unchanged(e63, up, lane)
            for lane in lanes:
                check_listener(e65, up, release, lane)
                e65.unchanged(e63, up, lane)
                results.append({
                    "backend": lane["backend"], "confirmed_history_rows": len(lane["visible"]),
                    "confirmed_revision": lane["snapshot"][0]["current"],
                    "terminal_sha256": lane["snapshot"][0]["record_sha256"],
                    "same_uuid_get_and_resume": True, "send_status": 404,
                    "health_after_refusal": True, "wrong_start_uuid_refused": True,
                    "missing_worker_refused": True, "same_size_worker_hash_refused": True,
                    "durable_history_unchanged": True,
                })
    finally:
        os.umask(mask)
    print(json.dumps({
        "results": results, "core_tree": core["tree"], "core_sha256": core["sha256"],
        "worker_tree": worker["tree"], "worker_sha256": worker["sha256"],
        "read_binaries_fixture_features": False, "seeded_synthetically": True,
        "configured_package_sandbox_verified": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
