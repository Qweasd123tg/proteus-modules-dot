#!/usr/bin/env python3
"""External, read-only lease witness for the exact two-send fixture.

Run alongside (not in) the native app/client. Never sends HTTP, opens/creates
a SQLite writer, takes a lock between client phases, or mounts archived data.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import select
import stat
import time
import uuid

HEX = re.compile(r"[0-9a-f]{64}\Z")
PHASE_REV = (2, 3, 4)
INTERVAL = .006


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def regular(path, cap=None):
    p = Path(path)
    info = p.lstat()
    check(p.is_absolute() and p.resolve(strict=True) == p and stat.S_ISREG(info.st_mode)
          and info.st_nlink == 1 and (cap is None or info.st_size <= cap), f"untrusted regular file {p.name}")
    return info


def private(p):
    info = p.lstat()
    check(p.is_absolute() and p.resolve(strict=True) == p and stat.S_ISDIR(info.st_mode)
          and not info.st_mode & 0o077 and info.st_uid == os.getuid(), "nonprivate fixture directory")
    return p


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    regular(path, 1 << 20)
    def unique(pairs):
        d = dict(pairs)
        check(len(d) == len(pairs), "duplicate fixture member")
        return d
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def need_hash(p, expected):
    regular(p)
    check(HEX.fullmatch(expected) and sha(p) == expected, "independent source fingerprint mismatch")
    return p


def canonical_uuid(v):
    i = uuid.UUID(v)
    check(i.int != 0 and str(i) == v, "noncanonical selected identity")
    return v


def authority(a):
    descriptor = load(need_hash(a.descriptor, a.descriptor_sha256))
    check(set(descriptor)=={"marker","marker_sha256","stage","receipt","verifier","verifier_sha256"},
          "unsupported activation descriptor")
    marker = need_hash(Path(descriptor["marker"]), descriptor["marker_sha256"])
    stage = need_hash(Path(descriptor["stage"]), a.stage_sha256)
    verifier = need_hash(Path(descriptor["verifier"]), descriptor["verifier_sha256"])
    control = load(marker)
    act = control["migration_activation"]
    receipt = need_hash(Path(descriptor["receipt"]), act["destination_receipt_sha256"])
    proof = load(receipt)
    m = proof["source_manifest"]
    scope, log_id, gen, session = (
        canonical_uuid(act[k]) for k in ("destination_scope","destination_log_id","destination_incarnation","source_session_id")
    )
    check(act["version"] == 1 and act["state"] == "activated_fixture"
          and control["deleted"] is False and control["deletes"] == {}
          and act["source_generation"] == control["generation"]
          and gen not in (control["generation"],control["incarnation"])
          and (scope,log_id,gen,session) == (proof["scope"],proof["log_id"],proof["incarnation"],m["session_id"])
          and proof["seal_sha256"] == act["destination_seal_sha256"]
          and m["typed_records_sha256"] == act["source_typed_records_sha256"]
          and proof["rows"] == m["source_last_seq"] == act["source_revision"]["session_seq"] == 8
          and m["source_history_revision"] == act["source_revision"]["history_revision"] == 2
          and m["images"] == [], "unsupported or foreign text-only prior origin")
    inputs = {p:sha(p) for p in (a.descriptor,marker,stage,receipt,verifier)}
    return scope, log_id, gen, session, inputs


def inode(info):
    return [info.st_dev, info.st_ino]


def busy(fd):
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    fcntl.flock(fd, fcntl.LOCK_UN)
    return False


def diagnostic_pid(fd):
    match = re.fullmatch(rb"pid=([1-9][0-9]*)\n",os.pread(fd,64,0))
    check(bool(match),"lease owner not reported by stable carrier")
    return int(match[1])


def wait_phase(observations, k, deadline, observe=None):
    p = observations / f"phase-{k}.json"
    while time.monotonic() < deadline:
        if observe is not None:
            observe()
        if p.exists():
            return load(p)
        time.sleep(INTERVAL)
    raise TimeoutError(f"timed out before phase {k}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for path in ("descriptor","artifact-root","observation-dir","report"):
        ap.add_argument("--"+path,type=Path,required=True)
    ap.add_argument("--descriptor-sha256",required=True)
    ap.add_argument("--stage-sha256",required=True)
    ap.add_argument("--native-sha256",help="when host /proc exposes the exact Core executable")
    a = ap.parse_args()
    artifact = private(a.artifact_root)
    observations = private(a.observation_dir)
    check(artifact != observations and not observations.is_relative_to(artifact),
          "monitor rendezvous must not be in the sandbox artifact mount")
    check(a.report.is_absolute() and a.report.parent.resolve(strict=True)==a.report.parent and not a.report.exists(),
          "report needs a fresh canonical output slot")
    scope, log_id, gen, session, inputs = authority(a)
    root = artifact / "destination"
    lock = root/scope/f".{log_id}.write.lock"
    slot = root/scope/log_id
    main_db = slot/"conversation.sqlite"
    deadline = time.monotonic()+25
    first = wait_phase(observations,0,deadline)
    owner0 = regular(lock,64)
    check(regular(main_db).st_size > 0, "selected native database absent")
    fd = os.open(lock,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    pidfd=None
    try:
        check(inode(owner0)==inode(os.fstat(fd)),"replaced stable inode")
        check(busy(fd),"selected writer did not hold the real Linux lease")
        owner = diagnostic_pid(fd)
        # Same-thread fixture runner normally shares PID namespace. Test
        # identity remains observable through carrier diagnostics if pidfd
        # or exact /proc executable is unavailable in this host setup.
        if hasattr(os,"pidfd_open"):
            try: pidfd=os.pidfd_open(owner)
            except OSError: pass
        exited=select.poll()
        if pidfd is not None:
            exited.register(pidfd,select.POLLIN)
        exe_verified = False
        if a.native_sha256:
            check(bool(HEX.fullmatch(a.native_sha256)), "malformed expected native executable fingerprint")
            try:
                actual = sha(Path(f"/proc/{owner}/exe"))
            except OSError:
                pass
            else:
                check(actual == a.native_sha256, "visible lease owner is not the exact fixture binary")
                exe_verified = True
        samples=0
        phases=[]
        def locked():
            nonlocal samples
            check(inode(regular(lock,64))==inode(owner0) and diagnostic_pid(fd)==owner,
                  "stable slot changed inode or writer pid")
            check(busy(fd),"writer lease was externally obtainable during live turn sequence")
            check(pidfd is None or not exited.poll(0),"native lease owner process exited between confirmed turns")
            samples+=1
        for k,revi in enumerate(PHASE_REV):
            phase=first if k==0 else wait_phase(observations,k,time.monotonic()+16,observe=locked)
            check(set(phase)=={"phase","history_revision"} and phase["phase"]==k and phase["history_revision"]==revi,
                  "host client did not observe the expected settled revision")
            locked()
            check({x.name for x in root.iterdir()}=={scope} and {x.name for x in (root/scope).iterdir()}
                  =={log_id,lock.name},"another writable destination appeared")
            phases.append({"phase":k,"history_revision":revi,"contender_held_out":True})
            acker=os.open(observations/f"phase-{k}.ack",
                         os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
            os.close(acker)
        after=time.monotonic()+16
        while time.monotonic()<after:
            check(inode(regular(lock,64))==inode(owner0) and diagnostic_pid(fd)==owner,
                  "writer release changed ownership path or diagnostic")
            if not busy(fd):
                break
            time.sleep(INTERVAL)
        else:
            raise TimeoutError("same lease inode did not become obtainable after end of live owner")
        check({p:sha(p) for p in inputs}==inputs,"archived authority/stage changed during stay")
        proof={
            "session_id":session,"scope":scope,"log_id":log_id,"generation":gen,
            "fixture_descriptor_sha256":a.descriptor_sha256,"stage_sha256":a.stage_sha256,
            "same_lock_inode":inode(owner0),"same_reported_writer_pid":owner,
            "native_pidfd_visible":pidfd is not None,"native_executable_pin_verified_if_visible":exe_verified,
            "sampled_busy_count_through_both_turns":samples,"sample_interval_seconds_nominal":INTERVAL,
            "confirmed_phases":phases,"same_lock_obtainable_after_last_phase":True,
            "archive_marker_stage_receipt_and_verifier_hashes_unchanged":True,
            "observer_started_no_database_or_http_writer":True,
        }
        with os.fdopen(os.open(a.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"w") as out:
            json.dump(proof,out,indent=2)
            out.write("\n")
        print(json.dumps(proof))
    finally:
        os.close(fd)
        if pidfd is not None: os.close(pidfd)


if __name__=="__main__":
    main()
