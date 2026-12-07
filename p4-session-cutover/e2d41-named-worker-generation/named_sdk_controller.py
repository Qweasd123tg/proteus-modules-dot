"""Synthetic named SDK: cold V3 bind, kill before Open, and cold V3 write from the same head."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve()
DURABLE = "1f48d9c95208baef41ab26d7427282878f7a45f8a9c6d54c204f58615894cb70"
BASE = "app_server::http::tests::migrated_text::selected_sdk::"
PHASES = ("publish", "resume", "lost", "resume-again")
TURNS = ("publish", "resume", "resume-again")

def hash_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def import_pinned(path):
    assert hash_file(path) == DURABLE
    spec = importlib.util.spec_from_file_location("durable", path)
    assert spec and spec.loader
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
    return d

def one(d, p, root, phase, donor, bins):
    d.own_descendants()
    lost = phase == "lost"
    n = 2 if lost else TURNS.index(phase)
    c = root / "temp" / "custody"
    d.files(c, bool(n))
    core, worker, ref, legacy = bins
    out = p.mk(root, phase)
    env = dict(PATH="/usr/bin:/bin", HOME=str(root / "home"), TMPDIR=str(root / "temp"),
               PROTEUS_E2D27_CONTROL=str(out), PROTEUS_TEST_E2D4_BACKEND=donor,
               PROTEUS_E2D30_PHASE="resume" if n else "publish", PROTEUS_E2D30_CUSTODY=str(c),
               PROTEUS_E2D27_SDK_BIN=str(worker), PROTEUS_E2D27_SDK_SHA256=p.digest(worker),
               PROTEUS_TEST_REFERENCE_MODULE=str(ref), PROTEUS_TEST_SESSION_STORAGE_MODULE=str(legacy))
    if n:
        # Evidence for Core's test assertions only; prior output isn't passed to the worker.
        env["PROTEUS_E2D30_PRIOR_CONTROL"] = str(root / TURNS[n-1])
    else:
        env["PROTEUS_E2D29_GENESIS"] = "1"
    test = BASE + {
        "publish":"e2d38_ordinary_send_persists_from_matched_confirmed_first",
        "resume":"e2d38_ordinary_send_persists_from_matched_confirmed_first",
        "lost":"e2d41_named_sdk_exit_before_open_never_falls_back",
        "resume-again":"e2d41_named_sdk_persists_confirmed_turn",
    }[phase]
    with subprocess.Popen([str(core), "--ignored", "--exact", test, "--nocapture", "--test-threads=1"],
                          cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          start_new_session=True) as child:
        try:
            raw = child.communicate(timeout=90)[0]
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            print(child.communicate()[0].decode(errors="replace"), flush=True)
            raise
        log = raw.decode(errors="replace")
        print(log, flush=True)
        assert child.returncode == 0 and log.count("1 passed; 0 failed") == 1
        app = child.pid
    adopted = d.reap_descendants()
    boot = p.record(out, "bootstrap.json")
    worker = boot["worker_pid"]
    assert worker != app
    named_file = "selected-sdk-bound.json"
    if n == 2:
        assert p.record(out, named_file) == dict(module_id="selected-sqlite", worker_pid=worker,
            rejected_raw_id=True, rejected_wrong_launch=True, rejected_duplicate_claim=True)
    else:
        assert not (out / named_file).exists()
    if lost:
        report, = map(json.loads, re.findall(r"E2D41_EXIT_RESULT=(\{[^\n]+\})", log))
        assert report == dict(worker_pid=worker, generation_after=2, pid_after=None,
                              legacy_calls=0, history=6, revision={"session_seq":2,"history_revision":4})
        assert not (out / "result.json").exists()
        p.create(out / "exit-oracle.json", report)
    else:
        got = p.record(out, "result.json")
        report, = map(json.loads, re.findall(r"E2D(?:29|30)_CORE_RESULT=(\{[^\n]+\})", log))
        assert worker == got["worker_pid"] == report["worker_pid"]
        assert report["generation"] == 1 and report["legacy_calls"] == 0
        assert got["facts"] == report["facts"] == 5
        assert len(got["history"]) == got["messages"] == report["messages"] == 4 + 2*n
        assert got["revision"] == report["revision"] == got["terminal"]["receipt"]["current"]
        assert report.get("matched_first_constructor") is (True if n == 1 else None)
        assert report.get("matched_progress_constructor") is (True if n == 2 else None)
        assert report.get("named_sdk_module") == ("selected-sqlite" if n == 2 else None)
    for i, name in enumerate(("matched-first.json", "matched-progress.json"), 1):
        if i != n:
            assert not (out / name).exists()
            continue
        match = p.record(out, name)
        launch = boot["launch"]
        assert match["init"]["backend"] == donor
        assert match["request"]["expected_session_id"] == launch["binding"]["session_id"]
        assert match["reply"]["terminal"] == launch["expected_head"]["receipt"]
        assert match["reply"]["state"] == boot["seed"]["seed"]
    p.reaped(app, worker)
    d.files(c, True)
    p.create(out / "phase-oracle.json", dict(
        pids=[os.getpid(), app, worker], adopted_reaped=adopted,
        record=d.fingerprint(p, c/d.SUBDIR/d.RECORD), baseline=d.fingerprint(p, c/"baseline.json"),
        physical=p.witness_state(root,c,boot["launch"])))

def verify(p, root, donor):
    dirs = [root / phase for phase in TURNS]
    boots = [p.record(q, "bootstrap.json") for q in dirs]
    ends = [p.record(q, "result.json") for q in dirs]
    oracles = [p.record(q, "phase-oracle.json") for q in dirs]
    failed_boot = p.record(root / "lost", "bootstrap.json")
    failed = p.record(root / "lost", "phase-oracle.json")
    failed_report = p.record(root / "lost", "exit-oracle.json")
    all_oracles = [*oracles[:2], failed, oracles[2]]
    assert len(set(sum([o["pids"] for o in all_oracles], []))) == 12
    assert failed_report["worker_pid"] == failed["pids"][2]
    assert failed_boot["worker_pid"] != boots[2]["worker_pid"]
    assert failed_boot["launch"] == boots[2]["launch"]
    assert failed_boot["seed"] == boots[2]["seed"]
    for field in ("record", "baseline", "physical"):
        assert all(oracles[0][field] == o[field] for o in all_oracles)
    for i, (b, e) in enumerate(zip(boots, ends)):
        launch, t = b["launch"], e["terminal"]["receipt"]
        expected_head = ({"state": "sealed_base"} if not i else
                         {"state":"terminal", "receipt":ends[i-1]["terminal"]["receipt"]})
        assert launch["expected_head"] == expected_head
        for field in ("binding", "base_seal_sha256"):
            assert launch[field] == boots[0]["launch"][field]
        seed = b["seed"]["seed"]["conversation"]["messages"]
        assert len(seed) == 2+i*2 and (not i or seed == ends[i-1]["history"])
        assert e["history"][:len(seed)] == seed and len(e["history"]) == len(seed)+2
        assert t["current"] == e["revision"] == {"session_seq":i+1, "history_revision":i+3}
        assert t["predecessor"] == {"session_seq":i, "history_revision":i+2}
    assert len({json.dumps(e["terminal"]["receipt"]["owner"], sort_keys=True) for e in ends}) == 3
    print("E2D41_NAMED_SDK=" + json.dumps(dict(
        donor=donor, receiver="sqlite", history=[4,6,8], revisions=[e["revision"] for e in ends],
        pids=[o["pids"] for o in all_oracles], adopted_reaped=[o["adopted_reaped"] for o in all_oracles],
        before_open_exit_preserved_head=True, second_worker_not_started_on_failure=True,
        selected_sdk_module="selected-sqlite",
        prior_tree_exited=True, original_and_neighbor_unchanged=True, same_receiver_inode=True,
        stable_record_and_baseline=True, ordinary_legacy_calls=0, installed_product=False)), flush=True)

def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("durable", type=Path)
    a.add_argument("earlier", type=Path)
    a.add_argument("elf", nargs=4, type=Path)
    a.add_argument("--core-sha256", required=True)
    a.add_argument("--sdk-sha256", required=True)
    a.add_argument("--child", choices=PHASES)
    a.add_argument("--backend", choices=("jsonl","sqlite"))
    a.add_argument("--root", type=Path)
    args = a.parse_args()
    if not __debug__:
        raise SystemExit("requires Python assertions")
    os.umask(0o077)
    dpath, epath = (x.resolve(strict=True) for x in (args.durable, args.earlier))
    d = import_pinned(dpath)
    p = d.previous(epath)
    bins = [x.resolve(strict=True) for x in args.elf]
    assert tuple(map(hash_file,bins)) == (args.core_sha256, args.sdk_sha256, d.REFERENCE, d.LEGACY)
    if args.child:
        assert args.root and args.backend
        one(d,p,args.root.resolve(strict=True),args.child,args.backend,bins)
        return
    assert not args.root and not args.backend
    with tempfile.TemporaryDirectory(prefix="proteus-e2d41-") as td:
        for donor in ("jsonl","sqlite"):
            root = p.mk(Path(td),donor)
            p.mk(root,"home")
            p.mk(p.mk(p.mk(root,"temp"),"custody"), d.SUBDIR)
            for phase in PHASES:
                cmd = [sys.executable,"-I","-B",str(HERE),str(dpath),str(epath),*map(str,bins),
                       "--core-sha256",args.core_sha256,"--sdk-sha256",args.sdk_sha256,
                       "--child",phase,"--backend",donor,"--root",str(root)]
                with subprocess.Popen(cmd,cwd=root,env={"PATH":"/usr/bin:/bin"}) as proc:
                    try:
                        assert proc.wait(timeout=115) == 0
                    finally:
                        if proc.poll() is None:
                            proc.kill()
                            proc.wait()
                    pid = proc.pid
                pids = p.record(root / phase,"phase-oracle.json")["pids"]
                assert pids[0] == pid and len(set(pids)) == len(pids) == 3
                p.reaped(*pids)
            verify(p, root, donor)

if __name__ == "__main__":
    main()
