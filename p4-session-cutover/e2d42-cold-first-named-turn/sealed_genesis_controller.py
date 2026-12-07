"""Linux synthetic proof: publisher exits unwritten; a fresh named SDK makes the first turn."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile

DURABLE = "1f48d9c95208baef41ab26d7427282878f7a45f8a9c6d54c204f58615894cb70"
BASE = "app_server::http::tests::migrated_text::selected_sdk::"
PUBLISH = "service::handoff::audit::tests::e2d4_anchor::selected_sdk_native_conversation"

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def load_durable(path):
    assert sha(path) == DURABLE
    spec = importlib.util.spec_from_file_location("durable", path)
    assert spec and spec.loader
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

def run(d, p, exe, name, root, env):
    with subprocess.Popen([str(exe), "--ignored", "--exact", name, "--nocapture", "--test-threads=1"],
            cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            start_new_session=True) as child:
        try:
            output = child.communicate(timeout=90)[0]
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            print(child.communicate()[0].decode(errors="replace"), flush=True)
            raise
        log = output.decode(errors="replace")
        print(log, flush=True)
        assert child.returncode == 0 and log.count("1 passed; 0 failed") == 1
        pid = child.pid
    d.reap_descendants()
    p.reaped(pid)
    return pid, log

def witness(p, d, root, c, launch):
    d.files(c, True)
    return (p.witness_state(root, c, launch), d.fingerprint(p, c/d.SUBDIR/d.RECORD),
            d.fingerprint(p, c/"baseline.json"))

def scenario(d, p, root, donor, bins, sdk_sha):
    core, sdk, reference, legacy = bins
    home = p.mk(root, "home")
    temp = p.mk(root, "temp")
    c = p.mk(temp, "custody")
    p.mk(c, d.SUBDIR)
    d.files(c, False)
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), TMPDIR=str(temp),
               PROTEUS_TEST_E2D4_BACKEND=donor,
               PROTEUS_TEST_REFERENCE_MODULE=str(reference), PROTEUS_TEST_SESSION_STORAGE_MODULE=str(legacy))
    pin_pid, log = run(d,p,core,BASE+"e2d42_synthetic_profile_pin",root,env)
    profile_pin, = re.findall(r"E2D42_PROFILE_PIN=([0-9a-f]{64})\b",log)
    env.update(PROTEUS_E2D30_CUSTODY=str(c))
    pub = p.mk(root,"publish")
    pub_pid, _ = run(d,p,sdk,PUBLISH,root,dict(env, PROTEUS_E2D27_CONTROL=str(pub),
        PROTEUS_E2D30_PHASE="publish", PROTEUS_E2D29_GENESIS="1", PROTEUS_E2D42_GENESIS="publish-only",
        PROTEUS_E2D38_PROFILE_PIN=profile_pin))
    published = p.record(pub,"published-genesis.json")
    assert set(published) == {"init","request","reply","launch"}
    launch = published["launch"]
    assert launch["expected_head"] == {"state":"sealed_base"}
    assert published["init"]["backend"] == donor and published["init"]["profile"]["effective_sha256"] == profile_pin
    assert published["request"]["expected_session_id"] == launch["binding"]["session_id"]
    assert published["reply"]["binding"] == launch["binding"]
    assert not any((pub/n).exists() for n in ("result.json","selected-sdk-bound.json","bootstrap.json"))
    before = witness(p,d,root,c,launch)
    rows = published["reply"]["seed"]["conversation"]["messages"]
    assert len(rows) == 2
    previous = None
    pids = [pin_pid, pub_pid]
    revisions = []
    for n, (phase, test) in enumerate((("first","e2d42_first_named_sdk_turn_after_sealed_publication"),
                                  ("resume","e2d38_ordinary_send_persists_from_matched_confirmed_first"))):
        out = p.mk(root, phase)
        e = dict(env, PROTEUS_E2D27_CONTROL=str(out), PROTEUS_E2D30_PHASE="resume",
                 PROTEUS_E2D27_SDK_BIN=str(sdk), PROTEUS_E2D27_SDK_SHA256=sdk_sha)
        if n:
            e["PROTEUS_E2D30_PRIOR_CONTROL"] = str(root/"first")
        pid, log = run(d,p,core,BASE+test,root,e)
        boot, done = p.record(out,"bootstrap.json"), p.record(out,"result.json")
        report, = map(json.loads,re.findall(r"E2D(?:29|30)_CORE_RESULT=(\{[^\n]+\})",log))
        worker, reader = done["worker_pid"], done["reader_pid"]
        assert report["worker_pid"] == boot["worker_pid"] == worker and reader == report["reader_pid"]
        assert done["facts"] == report["facts"] == 5 and report["generation"] == 1 and report["legacy_calls"] == 0
        assert boot["launch"]["binding"] == launch["binding"]
        assert boot["launch"]["base_seal_sha256"] == launch["base_seal_sha256"]
        assert witness(p,d,root,c,boot["launch"]) == before
        assert boot["seed"]["seed"]["conversation"]["messages"] == rows
        assert done["history"][:len(rows)] == rows and len(done["history"]) == done["messages"] == report["messages"] == 4+2*n
        terminal = done["terminal"]["receipt"]
        assert terminal["current"] == done["revision"] == report["revision"] == {"session_seq":n+1,"history_revision":n+3}
        assert terminal["predecessor"] == {"session_seq":n,"history_revision":n+2}
        if previous is None:
            assert boot["launch"] == launch and boot["source_seed_sha256"] == published["reply"]["canonical_seed_sha256"]
            assert p.record(out,"matched-genesis.json") == {k:published[k] for k in ("init","request","reply")}
            assert p.record(out,"selected-sdk-bound.json") == dict(module_id="selected-sqlite",worker_pid=worker,
                        rejected_raw_id=True,rejected_wrong_launch=True,rejected_duplicate_claim=True)
            assert report["matched_genesis_constructor"] is True and report["named_sdk_module"] == "selected-sqlite"
        else:
            assert boot["launch"]["expected_head"] == {"state":"terminal","receipt":previous}
            assert terminal["owner"] != previous["owner"] and report["matched_first_constructor"] is True
        rows, previous = done["history"], terminal
        revisions.append(terminal["current"])
        pids.extend((pid,worker,reader))
        p.reaped(*pids)
    assert len(set(pids)) == len(pids)
    print("E2D42_NAMED_GENESIS="+json.dumps(dict(donor=donor,receiver="sqlite",history=[2,4,6],
        revision=revisions, pids=pids, publisher_exited_before_first_core=True, independently_matched_v1=True,
        first_writer="selected-sqlite", subsequent_v2_is_raw_fixture=True, stable_receiver_inode=True,
        donor_and_sibling_unchanged=True, ordinary_legacy_calls=0, installed_product=False)),flush=True)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("durable",type=Path)
    a.add_argument("earlier",type=Path)
    a.add_argument("elf",nargs=4,type=Path)
    a.add_argument("--core-sha256",required=True)
    a.add_argument("--sdk-sha256",required=True)
    args=a.parse_args()
    if not __debug__:
        raise SystemExit("requires Python assertions")
    os.umask(0o077)
    d=load_durable(args.durable.resolve(strict=True))
    p=d.previous(args.earlier.resolve(strict=True))
    bins=[x.resolve(strict=True) for x in args.elf]
    assert tuple(map(sha,bins)) == (args.core_sha256,args.sdk_sha256,d.REFERENCE,d.LEGACY)
    d.own_descendants()
    with tempfile.TemporaryDirectory(prefix="proteus-e2d42-") as td:
        for donor in ("jsonl","sqlite"):
            scenario(d,p,p.mk(Path(td),donor),donor,bins,args.sdk_sha256)

if __name__=="__main__":
    main()
