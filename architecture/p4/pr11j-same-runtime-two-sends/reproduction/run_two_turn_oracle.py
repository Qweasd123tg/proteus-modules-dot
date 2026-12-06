#!/usr/bin/env python3
"""Run one exact synthetic listener binary and its independently pinned loopback client."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from loopback_probe import json_digest,must

PREFIX = "app_server::http::tests::migrated_text::socket::"
PROBE = Path(__file__).resolve().with_name("two_turn_probe.py")
COMPARE = PROBE.with_name("verify_two_turn.py")
PHYSICAL_EXPECTED = "19c89dd4d65bd0bba170525e026314f2bc26b82cc0f3e076386b159f2e2174f8"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def canonical_file(s):
    p=Path(s)
    must(p.is_absolute() and p.resolve(strict=True)==p and p.is_file(),"expected canonical trusted input file")
    return p


def checked_file(path,digest):
    must(sha(path)==digest,"trusted fixture pin differs")
    return path


def run(a):
    binary=checked_file(a.binary,a.binary_sha)
    reference=checked_file(a.reference,a.reference_sha)
    descriptor=checked_file(a.descriptor,a.descriptor_sha)
    stock_seed=checked_file(a.stock_seed,a.stock_seed_sha)
    stock_birth=checked_file(a.stock_birth,a.stock_birth_sha)
    checked_file(PROBE.with_name("verify_committed_http_db.py"),PHYSICAL_EXPECTED)
    must(a.test_name.startswith(PREFIX) and "two_turn" in a.test_name,"must target the exact positive two-turn proof")
    sidecar=None
    if a.lease_observer:
        sidecar=checked_file(a.lease_observer,a.lease_observer_sha)
        must(a.stage_sha256 and len(a.stage_sha256)==64,"lease observer also requires independently pinned stage bytes")
    birth=json.loads(stock_birth.read_bytes())
    seed=json.loads(stock_seed.read_bytes())
    must(json_digest(seed)==birth["canonical_seed_sha256"],"independent stock witness pin differs")
    must(birth["boundary"]=={"session_seq":0,"history_revision":2} and len(seed["conversation"]["messages"])==2,
         "runner is scoped to the exact text-only v2 synthetic corpus")
    d=json.loads(descriptor.read_bytes())
    must(set(d)=={"marker","marker_sha256","stage","receipt","verifier","verifier_sha256"},"wrong activation descriptor")
    sources={name:canonical_file(d[name]) for name in ("marker","stage","receipt","verifier")}
    must(len(set(sources.values()))==4 and sha(sources["marker"])==d["marker_sha256"] and sha(sources["verifier"])==d["verifier_sha256"],
         "activation input changed")
    if sidecar:
        checked_file(sources["stage"],a.stage_sha256)
    prepared=sources["stage"].parent
    must(sources["receipt"].parent==prepared and set(p.name for p in prepared.iterdir())==
         {sources["stage"].name,sources["receipt"].name} and not prepared.stat().st_mode&0o077,
         "would mount more than the trusted stage pair")
    must(a.out==a.out.resolve(strict=True) and a.out.is_dir() and not a.out.stat().st_mode&0o077,
         "expected private canonical output root")
    output=Path(tempfile.mkdtemp(prefix="two-turn.",dir=a.out))
    artifacts=output/"artifacts"
    artifacts.mkdir(mode=0o700)
    print(output,flush=True)
    initial={path:sha(path) for path in (reference,descriptor,binary,*sources.values(),stock_seed,stock_birth)}
    cmd=["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc",
         "--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64",
         "--symlink","usr/bin","/bin","--ro-bind",str(binary),"/runner/http-libtest",
         "--ro-bind",str(reference),"/runner/reference-module",
         "--ro-bind",str(descriptor),"/runner/trusted-descriptor.json",
         "--bind",str(artifacts),"/artifacts","--tmpfs","/tmp","--chdir","/artifacts",
         "--clearenv","--setenv","PATH","/usr/bin","--setenv","HOME","/artifacts","--setenv","TMPDIR","/tmp",
         "--setenv","PROTEUS_TEST_REFERENCE_MODULE","/runner/reference-module",
         "--setenv","PROTEUS_TEST_SESSION_STORAGE_MODULE","/unavailable/old-worker",
         "--setenv","PROTEUS_TEST_MIGRATED_TEXT_DESCRIPTOR","/runner/trusted-descriptor.json",
         "--setenv","PROTEUS_TEST_MIGRATED_TEXT_ARTIFACT_DIR","/artifacts",
         "--setenv","PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256",birth["canonical_seed_sha256"]]
    for path in (sources["marker"],sources["verifier"],prepared):
        cmd += ["--ro-bind",str(path),str(path)]
    cmd += ["--","/runner/http-libtest","--ignored","--exact",a.test_name,"--test-threads=1","--nocapture"]
    log_path=output/"native.log"
    ready=artifacts/"ready.json"
    client=artifacts/"client-done"
    observer=None
    observation=output/"lease-phases"
    scope_report=output/"lease.json"
    if sidecar:
        observation.mkdir(mode=0o700)
        with (output/"lease.log").open("xb") as log:
            observer=subprocess.Popen([sys.executable,"-B",str(sidecar),"--descriptor",str(descriptor),
                         "--descriptor-sha256",a.descriptor_sha,"--stage-sha256",a.stage_sha256,
                         "--artifact-root",str(artifacts),"--observation-dir",str(observation),
                         "--report",str(scope_report),"--native-sha256",a.binary_sha],stdin=subprocess.DEVNULL,
                          stdout=log,stderr=subprocess.STDOUT)
    with log_path.open("xb") as log:
        proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            end=time.monotonic()+12
            while not ready.exists() and proc.poll() is None and time.monotonic()<end:
                time.sleep(.02)
            must(ready.is_file() and proc.poll() is None and not ready.stat().st_mode&0o077,
                 "native listener exited/did not publish a private rendezvous")
            probe_args=[sys.executable,"-B",str(PROBE),"--ready",str(ready),"--result",str(client),
                        "--session-id",birth["session_id"],"--seed-messages-sha256",
                        json_digest(seed["conversation"]["messages"]),"--expect-third-refused"]
            if observer is not None:
                probe_args.extend(["--observation-dir",str(observation)])
            subprocess.run(probe_args,timeout=14,check=True)
            must(proc.wait(timeout=8)==0,"exact native listener test failed after external verification")
            if observer is not None:
                must(observer.wait(timeout=8)==0 and scope_report.is_file(),"independent lease observer failed")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill();proc.wait(timeout=2)
            if observer is not None and observer.poll() is None:
                observer.terminate()
                try:
                    observer.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    observer.kill()
                    observer.wait(timeout=2)
            # Do not persist ephemeral bearer token even when the native test fails.
            ready.unlink(missing_ok=True)
    must("1 passed; 0 failed;" in log_path.read_text(),"exact native listener test did not run")
    must({path:sha(path) for path in initial}==initial,"one or more immutable source inputs changed")
    database=artifacts/"destination"/birth["scope"]/birth["log_id"]/"conversation.sqlite"
    evidence=artifacts/"socket-two-turn-receipt.json"
    out=output/"success.json"
    with out.open("xb") as stream:
        subprocess.run([sys.executable,"-B",str(COMPARE),"--database",str(database),
                        "--client",str(client),"--client-sha",sha(client),"--native",str(evidence),"--native-sha",sha(evidence),
                        "--stock-seed",str(stock_seed),"--stock-seed-sha",a.stock_seed_sha,
                        "--stock-birth",str(stock_birth),"--stock-birth-sha",a.stock_birth_sha],
                       check=True,stdout=stream,timeout=4)
    print(out.read_text(),end="")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("binary","reference","descriptor","stock-seed","stock-birth"):
        p.add_argument("--"+flag,required=True,type=canonical_file)
        p.add_argument("--"+flag+"-sha",required=True)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--test-name",required=True)
    p.add_argument("--lease-observer",type=canonical_file)
    p.add_argument("--lease-observer-sha")
    p.add_argument("--stage-sha256")
    run(p.parse_args())


if __name__=="__main__":
    main()
