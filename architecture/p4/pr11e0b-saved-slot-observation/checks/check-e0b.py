#!/usr/bin/env python3
"""Synthetic native E0b saved-slot witness. Requires two reviewed, SHA-pinned Linux ELFs."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

PRODUCE = "service::handoff::audit::tests::bd_legacy::committed_rows_for_cross_process_owner"
ENV = "PROTEUS_INTERNAL_RECORD_STORE"
SLOT = "stock_owner_observation_private"
METHOD = SLOT + ".observe"
MODE = "owner-resolution-v1"
ROLES = ["primary", "assistant"]
LIMIT = 1 << 20
FLOOR = 2 << 30
HEX = re.compile(r"[0-9a-f]{64}")
PROFILE = b'{"permission_mode":"normal","role_path":["primary","assistant"]}'
EFFECTIVE_PREIMAGE = b"fixture: effective selected configuration"


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def elf(path, expected):
    path = path.resolve(strict=True)
    need(stat.S_ISREG(path.stat().st_mode) and os.access(path, os.X_OK)
         and HEX.fullmatch(expected) and file_sha(path) == expected, "unmatched native artifact")
    with path.open("rb") as f:
        need(f.read(4) == b"\x7fELF", "not an ELF")
    return path


def mkdir(path):
    path.mkdir(mode=0o700)
    return path


def env_of(lane, name):
    cwd = mkdir(lane / name)
    return cwd, dict(PATH="/usr/bin:/bin", LANG="C", HOME=str(mkdir(cwd / "home")),
                     TMPDIR=str(mkdir(cwd / "tmp")))


def owned_dir(value, inside):
    p = Path(value)
    need(p.is_absolute() and p != inside and p.is_relative_to(inside)
         and p.resolve(strict=True) == p and p.is_dir(), "producer returned foreign directory")
    return p


def libtest(exe, test, cwd, env, expected):
    proc = subprocess.run([exe, "--exact", test, "--ignored", "--nocapture", "--test-threads=1"],
                          cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=60)
    need(proc.returncode == 0 and len(proc.stdout) < LIMIT, "native fixture failed")
    lines = proc.stdout.decode().splitlines()
    need(lines.count("running 1 test") == 1 and
         sum(s.startswith("test result: ok. 1 passed; 0 failed; 0 ignored;") for s in lines) == 1,
         "exactly one native fixture must execute")
    out = {}
    for s in lines:
        s = s.removeprefix("test " + test + " ... ")
        k, sep, v = s.partition("=")
        if sep and k in expected:
            need(k not in out, "duplicate native witness field")
            out[k] = v
    need(set(out) == set(expected), "missing native witness field")
    return out


def fixture(modules, cwd, env, backend):
    env = dict(env, PROTEUS_BD_BACKEND=backend, PROTEUS_E0_EXPORT="1")
    fields = libtest(modules, PRODUCE, cwd, env, ["E0_OWNER_FIXTURE_JSON", "E0_OWNER_FIXTURE_SHA256"])
    raw = fields["E0_OWNER_FIXTURE_JSON"]
    need(sha(raw.encode()) == fields["E0_OWNER_FIXTURE_SHA256"], "synthetic oracle bytes do not match")
    obj = json.loads(raw)
    need(type(obj["schema"]) is int and obj["schema"] == 1 and obj["backend"] == backend
         and obj["role_path"] == ROLES and obj["permission_mode"] == "normal", "wrong synthetic fixture")
    tmp = Path(env["TMPDIR"])
    roots = [owned_dir(obj[k], tmp) for k in ("config_root", "workspace_path", "prepared_root", "receiver_root")]
    need(len(set(roots)) == 4 and all(x.parent == tmp for x in roots)
         and all((x.stat().st_mode & 0o077) == 0 for x in roots[2:]), "fixture roots not disjoint/private")
    cfg, work, *_ = roots
    profile = cfg / "synthetic-profile.json"
    need(obj["profile_path"] == str(profile) and profile.resolve(strict=True) == profile
         and stat.S_ISREG(profile.lstat().st_mode) and profile.stat().st_nlink == 1
         and profile.read_bytes() == PROFILE and obj["profile_sha256"] == sha(PROFILE)
         and obj["effective_profile_sha256"] == sha(EFFECTIVE_PREIMAGE)
         and obj["effective_profile_sha256"] != obj["profile_sha256"],
         "fixture differs from independent synthetic profile pins")
    for label in ("retired", "sibling"):
        row = obj[label]
        session = row["session"]
        need(set(session) == {"session_id","key"}, "unexpected locator schema")
        need(str(uuid.UUID(session["session_id"])) == session["session_id"],
             "producer did not return a canonical stock session UUID")
        slot = owned_dir(row["session_dir"], cfg)
        key = json.loads(session["key"])
        need(key["version"] == 1 and key["path"] == str(slot) and key["workspace"] == str(work)
             and re.fullmatch(r"[0-9]{10}", slot.name) and slot.parent.parent == cfg / "sessions",
             "not the original synthetic session")
    a, b = (Path(obj[k]["session_dir"]) for k in ("retired", "sibling"))
    need(a.parent == b.parent and a.name != b.name
         and obj["retired"]["session"]["session_id"] != obj["sibling"]["session"]["session_id"],
         "stock controls must be distinct slots in the same workspace")
    return obj


class Client:
    def __init__(self, child, slot, module):
        self.child, self.export, self.seq = child, dict(slot=slot, module_id=module), 0

    def call(self, method, payload):
        rid = f"h:7:{self.seq}"
        self.seq += 1
        if method != "initialize":
            payload = {"export":self.export, "lineage":{"root_invocation_id":rid,
                       "parent_invocation_id":None, "depth":0}, "params":payload}
        line = json.dumps(dict(jsonrpc="2.0", id=rid, method=method, params=payload)).encode() + b"\n"
        need(len(line) <= 16384, "oversize synthetic request")
        self.child.stdin.write(line)
        self.child.stdin.flush()
        deadline, buf = time.monotonic() + 10, bytearray()
        with selectors.DefaultSelector() as poll:
            poll.register(self.child.stdout, selectors.EVENT_READ)
            while b"\n" not in buf:
                need(poll.select(max(0, deadline - time.monotonic())), "worker reply timeout")
                part = os.read(self.child.stdout.fileno(), 16384)
                need(part and len(buf) + len(part) <= LIMIT, "truncated/oversize worker reply")
                buf.extend(part)
        need(buf.endswith(b"\n") and buf.count(b"\n") == 1, "unexpected extra worker frame")
        msg = json.loads(buf)
        need(msg.get("jsonrpc") == "2.0" and msg.get("id") == rid and "method" not in msg
             and ("result" in msg) != ("error" in msg), "unexpected response identity/kind")
        return msg

    def init(self, version, config):
        binding = dict(**self.export, contract_version=version, composition="select_one",
                       host_features=[], module_config=config)
        res = self.call("initialize", dict(protocol_version="v3", component_id="e0-proof",
                                          exports=[binding])).get("result", {})
        need(res.get("component_id") == "e0-proof" and res.get("protocol_version") == "v3"
             and len(res.get("exports", [])) == 1, "wrong worker manifest")
        manifest = res["exports"][0]
        need(all(manifest.get(k) == binding[k] for k in (*self.export, "contract_version", "composition")),
             "wrong typed export")
        if self.export["slot"] == SLOT:
            need(manifest.get("module_features") == [], "private export advertised extra features")


@contextlib.contextmanager
def worker(exe, lane, label, backend, config=None):
    cwd, env = env_of(lane, label)
    private = config is not None
    if private:
        env[ENV] = MODE
    with subprocess.Popen([exe], cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, bufsize=0) as child:
        try:
            c = Client(child, SLOT if private else "session_storage", "stock" if private else backend)
            c.init("v1" if private else "v2", config or {})
            yield c
            child.stdin.close()
            need(child.wait(timeout=10) == 0 and child.stdout.read(1) == b"", "unclean worker shutdown")
        finally:
            if child.poll() is None:
                child.kill()


def session_guard(row):
    slot = Path(row["session_dir"])
    ledger = slot.parent / ("." + slot.name + ".storage-control.json")
    entries = {}
    for p in (ledger, *sorted(slot.rglob("*"))):
        mode = p.lstat().st_mode
        need(stat.S_ISREG(mode) or stat.S_ISDIR(mode), "unexpected fixture node")
        entries[str(p)] = file_sha(p) if stat.S_ISREG(mode) else None
    return entries


def saved(row, expected=None):
    # These inputs come from the independent, prior fixture process, never an
    # observe result or an ownership marker. No caller-controlled path is sent.
    payload = {"saved_basename": Path(row["session_dir"]).name}
    if expected is not None:
        payload["expected_session_id"] = expected
    return payload


def refused(c, payload, text, why):
    error = c.call(METHOD, payload).get("error", {})
    need(error.get("code") == -32000 and text in error.get("message", ""), why)


def run(modules, matched, lane, backend):
    cwd, env = env_of(lane, "producer")
    case = fixture(modules, cwd, env, backend)
    retired, sibling = case["retired"], case["sibling"]
    ws = Path(case["workspace_path"])
    profile = Path(case["config_root"]) / "synthetic-profile.json"
    pin = sha(EFFECTIVE_PREIMAGE)
    right = dict(backend=backend, workspace=str(ws), **{k:case[k] for k in
                 ("config_root", "prepared_root", "receiver_root")}, profile=dict(
                 path=str(profile), file_sha256=sha(PROFILE), effective_sha256=pin,
                 role_path=ROLES, permission="normal"))
    original = {k:session_guard(case[k]) for k in ("retired", "sibling")}
    with worker(matched, lane, "matched", backend, right) as c:
        for row, other, expected in ((sibling, retired, "legacy_exact"),
                                     (retired, sibling, "committed_genesis")):
            refused(c, saved(row, other["session"]["session_id"]),
                    "saved session id differs from physical slot",
                    "same-workspace UUID mismatch did not fail at identity check")
            for kind, query in (("exact locator", {"session":row["session"]}),
                                ("saved basename and UUID", saved(row, row["session"]["session_id"])),
                                ("current occupant at basename", saved(row))):
                need(c.call(METHOD, query).get("result") == expected,
                     "incorrect matched classification by " + kind)
    wrong = dict(right, profile=dict(right["profile"], effective_sha256=sha(b"fixture: alternate selected configuration")))
    with worker(matched, lane, "changed", backend, wrong) as c:
        for query in ({"session":retired["session"]}, saved(retired),
                      saved(retired, retired["session"]["session_id"])):
            refused(c, query, "owner does not match effective selected profile, roles or mode",
                    "wrong profile did not produce binding-specific refusal")
    with worker(matched, lane, "stock", backend) as c:
        res = c.call("execute", {"operation":"open", "path":sibling["session_dir"]}).get("result", {})
        need(res.get("result") == "session" and res["descriptor"]["session"] == sibling["session"],
             "ordinary stock sibling did not open with same locator")
    need(original == {k:session_guard(case[k]) for k in original}, "stock donor/ledger bytes changed")
    return dict(direct_locator_both_states=True, saved_basename_with_expected_uuid_both_states=True,
                basename_alone_current_occupant_only_both_states=True,
                same_workspace_other_uuid_refused_both_states=True, different_effective_pin_refused=True,
                independently_checked_synthetic_pins=True, default_stock_sibling_open=True,
                donor_and_control_bytes_unchanged=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("fixture", "worker"):
        p.add_argument("--" + name + "-elf", required=True, type=Path)
        p.add_argument("--" + name + "-sha256", required=True)
    p.add_argument("--native-lock", type=Path, required=True)
    a = p.parse_args()
    os.umask(0o077)
    paths = [elf(getattr(a, n + "_elf"), getattr(a, n + "_sha256")) for n in ("fixture", "worker")]
    need(len(set(paths)) == 2, "two distinct native artifacts required")
    with a.native_lock.open("ab") as lock, tempfile.TemporaryDirectory(prefix="proteus-e0b-") as tmp:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        out = {}
        for backend in ("jsonl", "sqlite"):
            need(all(shutil.disk_usage(path).free >= FLOOR for path in (tmp, Path(__file__).parent)),
                 "stand below 2 GiB floor")
            out[backend] = run(*paths, mkdir(Path(tmp).resolve() / backend), backend)
        for n in ("fixture", "worker"):
            elf(getattr(a, n + "_elf"), getattr(a, n + "_sha256"))
    print(json.dumps(dict(scope="e0b-native-worker-only", result="passed", backends=out,
                          native_sha256={n:getattr(a, n + "_sha256") for n in ("fixture", "worker")})))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, KeyError, IndexError, ValueError, TypeError, OSError, subprocess.SubprocessError) as e:
        print("E0b check failed:", str(e) if isinstance(e, RuntimeError) else type(e).__name__, file=sys.stderr)
        sys.exit(1)
