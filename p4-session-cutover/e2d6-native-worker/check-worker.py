#!/usr/bin/env python3
"""Synthetic E2d6 production worker smoke. No network, Core startup or user sessions."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
import tempfile
from uuid import UUID

E0B = "8bc0ffcc43cd0ec5d23ca7f334bf8e82b6dc553ca4281abf559551f826c9e09b"
E2C1 = "8d4c7e15649b7eff9e908b59e1c9c3c1915723e6abc3bbe4cf361953f3f2c88f"
E2D3 = "c82ef39c8ecdbc464d3f41b087ca8907b322d5cfeb756b76c2424df198a46cd3"
FINGERPRINT_CORE = "b8d2b0560a51752443f7a693d1d2b26ca11c8c76ea05afc2e08d9c8a5e611f99"
PRODUCE = "service::handoff::audit::tests::e2d4_anchor::export_profile_bound_anchored_first_for_native_read"
SLOT = "stock_owner_anchored_first_private"
MODE = "owner-read-anchored-first-v1"
DOMAIN = "proteus.private.stock-anchored-first-selection/v1"
FLOOR = 2 << 30


def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def pinned_script(path, pin):
    path = path.resolve(strict=True)
    check(sha(path.read_bytes()) == pin, "controller source pin differs")
    return runpy.run_path(str(path))


def uid(text):
    parsed = UUID(text)
    check(bool(parsed.int) and str(parsed) == text, "invalid synthetic UUID")
    return text


def private_child(value, parent):
    p = Path(value)
    check(p.parent == parent and p.resolve(strict=True) == p, "root is not a direct private child")
    mode = p.stat()
    check(stat.S_ISDIR(mode.st_mode) and mode.st_uid == os.getuid() and not mode.st_mode & 0o077,
          "fixture root is not private")
    return p


def inspect_roots(d, case, tmp, backend, profile_bytes, effective):
    check(set(case) == {"schema","init","retired","sibling"} and type(case["schema"]) is int
          and case["schema"] == 1, "unexpected synthetic case envelope")
    init = case["init"]
    check(set(init) == {"backend","workspace","config_root","prepared_root","receiver_root","profile"}
          and init["backend"] == backend, "unexpected original Init")
    roots = {k: private_child(init[k], tmp) for k in ("config_root","workspace","prepared_root","receiver_root")}
    check(len(set(roots.values())) == 4, "synthetic storage roots overlap")
    cfg, ws = roots["config_root"], roots["workspace"]
    pf = cfg / "synthetic-profile.json"
    expected = dict(path=str(pf), file_sha256=sha(profile_bytes.encode()),
                    effective_sha256=effective, role_path=[], permission="normal")
    check(init["profile"] == expected and d["read"](pf) == profile_bytes.encode(),
          "stored synthetic profile differs from controller-created profile and Core fingerprint")
    slots,ids = {},{}
    for name in ("retired","sibling"):
        row = case[name]
        check(set(row) == {"session","session_dir"} and set(row["session"]) == {"key","session_id"},
              "unrecognized stock descriptor")
        p = Path(row["session_dir"])
        check(p.parent.parent == cfg / "sessions" and p.is_dir() and re.fullmatch("[0-9]{10}", p.name)
              and p.resolve(strict=True) == p, "unexpected stock path")
        ids[name] = uid(row["session"]["session_id"])
        k = json.loads(row["session"]["key"])
        check(type(k.get("version")) is int and k["version"] == 1 and k["path"] == str(p)
              and k["workspace"] == str(ws), "original locator changed")
        slots[name] = p
    check(slots["retired"].parent == slots["sibling"].parent and slots["retired"] != slots["sibling"]
          and ids["retired"] != ids["sibling"], "expected independent stock sessions")
    return roots,slots


def expected_response(d, case, gold, roots, slots):
    check(set(gold) == {"schema","state","terminal","source_file_sha256","control_sha256","body_sha256"}
          and type(gold["schema"]) is int and gold["schema"] == 1, "unexpected oracle envelope")
    alias = slots["retired"]
    marker = alias.parent / ("." + alias.name + ".storage-control.json")
    control_raw = d["read"](marker)
    journal = alias / ("journal.jsonl" if case["init"]["backend"] == "jsonl" else "journal.sqlite")
    check(sha(control_raw) == gold["control_sha256"] and sha(d["read"](journal)) == gold["source_file_sha256"],
          "sealed source or owner changed after producer exit")
    owner = json.loads(control_raw)["ownership"]
    check(set(owner) == {"kind","owner","expected_first_terminal"} and owner["kind"] == "conversation_committed_v2",
          "expected actual V2 owner")
    v1 = owner["owner"]
    session = case["retired"]["session"]
    sid = uid(session["session_id"])
    q = dict(saved_basename=alias.name, expected_session_id=sid)
    term = gold["terminal"]
    check(canon(term) == canon(owner["expected_first_terminal"]) and term["body_sha256"] == gold["body_sha256"]
          and v1["donor"] == session and v1["receiver_root"] == str(roots["receiver_root"])
          and v1["workspace"] == str(roots["workspace"]), "producer and durable pins disagree")
    binding = dict(scope=uid(v1["receiver_scope"]),log_id=uid(v1["receiver_log"]),session_id=sid,
                   incarnation=uid(v1["receiver_generation"]))
    check(term["current"] == dict(session_seq=1,history_revision=3)
          and gold["state"]["conversation"]["revision"] == term["current"]
          and len(gold["state"]["conversation"]["messages"]) == 4 and gold["state"]["usage"]["session_id"] == sid,
          "not the expected four-message canonical fixture")
    physical = roots["receiver_root"] / binding["scope"] / binding["log_id"]
    check(physical.is_dir() and physical.resolve(strict=True) == physical, "unexpected receiver slot")
    expected = dict(owner_selection_sha256=sha(canon([DOMAIN, case["init"], q])), binding=binding,
                    source_cutoff=v1["donor_revision"], base_seal_sha256=v1["receiver_base_sha256"],
                    terminal=term, state=gold["state"])
    return q, expected, physical


def probe(h, exe, pin, cwd, env, init, q):
    # The test host has already selected this exact stock executable, cwd and
    # profile. This one mode is fixed here, never selected by case or profile.
    check(h["file_sha"](exe) == pin and set(q) == {"saved_basename","expected_session_id"},
          "unexpected worker or selector")
    with subprocess.Popen([exe], cwd=cwd, env=dict(env, PROTEUS_INTERNAL_RECORD_STORE=MODE),
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          bufsize=0) as child:
        try:
            cli = h["Client"](child, SLOT, "stock")
            cli.init("v1", init)
            result = cli.call(SLOT + ".read_first", q)
            check("result" in result and "error" not in result, "matched anchored read failed")
            child.stdin.close()
            check(child.wait(timeout=10) == 0 and not child.stdout.read(1), "unclean matched process exit")
            return result["result"]
        finally:
            if child.poll() is None:
                child.kill()


def run(base, backend, h, c, d, core, producer, worker, worker_pin):
    # Physical profile and effective Core-loaded identity are captured before
    # any stock creation; no pin is rewritten after handoff.
    worker_cwd = h["mkdir"](base / "matched-worker")
    cfg = c["profile_bytes"](worker, worker_cwd, backend, "flat")
    fingerprint,env = h["env_of"](base,"fingerprint")
    path = fingerprint / "synthetic-profile.json"
    path.write_text(cfg)
    raw_sha = sha(cfg.encode())
    effective = h["libtest"](core, c["T_PROFILE"], fingerprint,
        dict(env,PROTEUS_E2B_PROFILE_FILE=str(path),PROTEUS_E2C1_PROFILE_SHAPE="flat"),
        ["E2B_EFFECTIVE_SHA256"])["E2B_EFFECTIVE_SHA256"]
    check(re.fullmatch("[0-9a-f]{64}",effective) and effective != raw_sha, "invalid Core profile digest")
    cwd, env = h["env_of"](base,"producer")
    env.update(PROTEUS_TEST_E2D4_BACKEND=backend,PROTEUS_TEST_E2D6_PROFILE_JSON=cfg,
               PROTEUS_TEST_E2D6_PROFILE_SHA256=raw_sha,PROTEUS_TEST_E2D6_EFFECTIVE_SHA256=effective,
               PROTEUS_TEST_E2D6_WORKER=str(worker),PROTEUS_TEST_E2D6_WORKER_SHA256=worker_pin)
    fields = h["libtest"](producer, PRODUCE, cwd, env, ["E2D6_CASE","E2D6_GOLDEN"])
    case, gold = (json.loads(fields[k]) for k in ("E2D6_CASE","E2D6_GOLDEN"))
    roots,slots = inspect_roots(d,case,Path(env["TMPDIR"]),backend,cfg,effective)
    q, expected, phys = expected_response(d,case,gold,roots,slots)
    # A single stock write-lock PID may change while obtaining the read fence;
    # the immutable database, WAL, source, manifests and sibling may not.
    pid = {slots["retired"].parent / ("." + slots["retired"].name + ".write.lock")}
    shm = phys / "conversation.sqlite-shm"
    observed = lambda:d["observe"](roots,pid,shm)
    before = observed()
    _, child_env = h["env_of"](base,"worker-home")
    # Every helper uses isolated paths, never the caller's inherited environment.
    for _ in range(2):
        reply = probe(h,worker,worker_pin,worker_cwd,child_env,case["init"],q)
        check(canon(reply) == canon(expected), "complete typed reply differs from independent oracle")
    changes = d["unchanged"](before,observed(),pid,shm)
    check(not list(worker_cwd.iterdir()), "stock child mutated its working directory")
    # Deliberately separate retained control-plane spec vs private verification
    # oracle. Neither file is supplied to the Modules worker above; the next
    # test admits only independent original selection, never the golden.
    for n,obj in [("case",case),("oracle",gold)]:
        with (base/(n+".json")).open("x",encoding="utf-8") as f:
            f.write(canon(obj).decode()+"\n")
    return dict(backend=backend, worker_reads=2, produced_once=True,
                whole_reply_matches=True, state_sha256=sha(canon(gold["state"])),
                independently_pinned_profile=True, **changes)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("e0b-controller","e2c1-controller","e2d3-controller","core-elf","producer-elf",
                 "worker-elf","native-lock","out-parent"):
        ap.add_argument("--"+name,type=Path,required=True)
    for name in ("producer-sha256","worker-sha256"):
        ap.add_argument("--"+name,required=True)
    a=ap.parse_args()
    os.umask(0o077)
    h=pinned_script(a.e0b_controller,E0B)
    c=pinned_script(a.e2c1_controller,E2C1)
    d=pinned_script(a.e2d3_controller,E2D3)
    core=h["elf"](a.core_elf,FINGERPRINT_CORE)
    producer=h["elf"](a.producer_elf,a.producer_sha256)
    worker=h["elf"](a.worker_elf,a.worker_sha256)
    check(len({core,producer,worker}) == 3, "need distinct reviewed native executables")
    parent=a.out_parent.resolve(strict=True)
    check(parent.is_dir() and shutil.disk_usage(parent).free > FLOOR + (32<<20), "insufficient fixture room")
    with a.native_lock.open("rb") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        base=Path(tempfile.mkdtemp(prefix="e2d6-matched-read-",dir=parent))
        results={}
        for backend in ("jsonl","sqlite"):
            results[backend]=run(h["mkdir"](base/backend),backend,h,c,d,core,producer,worker,a.worker_sha256)
        summary=dict(scope="synthetic exact non-test Modules child only; no Core router or UI",
                     worker_sha256=a.worker_sha256,producer_sha256=a.producer_sha256,
                     fingerprint_core_sha256=FINGERPRINT_CORE,cases=results)
        (base/"summary.json").write_bytes(canon(summary)+b"\n")
        print(json.dumps(dict(run=str(base),**summary)))


if __name__=="__main__":
    main()
