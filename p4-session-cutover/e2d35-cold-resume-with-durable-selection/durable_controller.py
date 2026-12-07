"""E2d35 native synthetic scenario; no admission bytes are handed across process generations."""
import argparse
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve()
PREVIOUS_SHA = "4a460d57269c4557bd4d9601aebe42d166087ed847436e9997364290b74fddf6"
CORE = "bdecbbaec047f840669d1f9f11a2f02853248815377555b6b8ff524a79d45152"
REFERENCE = "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"
LEGACY = "9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199"
RECORD = "prepared-selection-v1.json"
SUBDIR = "durable-selection"

def previous(path):
    import hashlib
    with path.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == PREVIOUS_SHA
    spec = importlib.util.spec_from_file_location("previous", path)
    p = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p)
    p.signal = signal  # E2d30 timeout-handler import
    return p

def files(c, published):
    assert not c.is_symlink() and c.resolve(strict=True) == c
    names = {p.name for p in c.iterdir()}
    assert names == ({SUBDIR, "baseline.json"} if published else {SUBDIR}), names
    d = c / SUBDIR
    assert not d.is_symlink() and d.is_dir() and d.stat().st_mode & 0o777 == 0o700
    assert {p.name for p in d.iterdir()} == ({RECORD} if published else set())

def fingerprint(p, path):
    assert path.resolve(strict=True) == path and not path.is_symlink()
    m = path.stat()
    assert stat.S_ISREG(m.st_mode) and m.st_nlink == 1 and not m.st_mode & 0o077
    assert 0 < m.st_size <= 256 * 1024
    # Test oracle only; never use this digest as a writer grant.
    return [m.st_dev, m.st_ino, p.digest(path)]

def own_descendants():
    # Linux test stand: orphaned grandchildren (including separate process
    # groups) stay observable by the controller instead of going to init.
    lib = ctypes.CDLL(None, use_errno=True)
    if lib.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), "cannot become test subreaper")

def reap_descendants():
    end = time.monotonic() + 8
    count = 0
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return count
        if pid > 0:
            count += 1
        elif time.monotonic() >= end:
            raise RuntimeError("synthetic process tree still has a running child")
        else:
            time.sleep(0.02)

def child(p, root, phase, kind, bins):
    own_descendants()
    c = root / "temp" / "custody"
    files(c, phase == "resume")
    if phase == "resume":
        assert not (root / "resume").exists()
    # phase() has already waited for its directly spawned Core when it calls
    # reaped(). First reap any adopted grandchildren, then verify both PIDs.
    original_reaped = p.reaped
    counts = []
    def reap_then_check(*pids):
        counts.append(reap_descendants())
        original_reaped(*pids)
    p.reaped = reap_then_check
    q = p.phase(root, phase, kind, bins)
    assert len(counts) == 1
    files(c, True)
    stamp = {
        "pids": [os.getpid(), q["app"], q["worker"]],
        "adopted_reaped": counts[0],
        "storage": p.witness_state(root, c, q["boot"]["launch"]),
        "record": fingerprint(p, c / SUBDIR / RECORD),
        "baseline": fingerprint(p, c / "baseline.json"),
    }
    p.create(root / phase / "phase-oracle.json", stamp)

def fresh(p, root, phase, kind, old, bins, sdk_hash):
    # No prior stdout, expected head, record bytes, or publication pin passed.
    cmd = [sys.executable, "-I", "-B", str(HERE), str(old), str(bins[0]), str(bins[1]),
           str(bins[2]), str(bins[3]), "--sdk-sha256", sdk_hash, "--child", phase,
           "--root", str(root), "--backend", kind]
    with subprocess.Popen(cmd, cwd=root, env={"PATH": "/usr/bin:/bin"}) as proc:
        try:
            assert proc.wait(timeout=115) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        controller = proc.pid
    # Only the three PIDs are needed for this barrier; no state from this
    # check is used to configure the next controller, Core or SDK worker.
    pids = p.record(root / phase, "phase-oracle.json")["pids"]
    assert pids[0] == controller and len(set(pids)) == len(pids) == 3
    p.reaped(*pids)

def pair(p, root, kind, old, bins, sdk_hash):
    p.mk(root, "home")
    c = p.mk(p.mk(root, "temp"), "custody")
    p.mk(c, SUBDIR)
    fresh(p, root, "publish", kind, old, bins, sdk_hash)
    fresh(p, root, "resume", kind, old, bins, sdk_hash)
    # Compare evidence only after both process generations have exited.
    ab, bb = [p.record(root / s, "bootstrap.json") for s in ("publish", "resume")]
    a, b = [p.record(root / s, "result.json") for s in ("publish", "resume")]
    ar, br = [p.record(root / s, "phase-oracle.json") for s in ("publish", "resume")]
    assert len(set(ar["pids"] + br["pids"])) == 6
    assert ar["storage"] == br["storage"]
    assert ar["record"] == br["record"] and ar["baseline"] == br["baseline"]
    assert ab["launch"]["expected_head"] == {"state":"sealed_base"}
    assert bb["launch"]["expected_head"] == {"state":"terminal","receipt":a["terminal"]["receipt"]}
    assert ab["launch"]["binding"] == bb["launch"]["binding"]
    assert ab["launch"]["base_seal_sha256"] == bb["launch"]["base_seal_sha256"]
    assert len(a["history"]) == a["messages"] == 4
    assert bb["seed"]["seed"]["conversation"]["messages"] == a["history"]
    assert len(b["history"]) == b["messages"] == 6 and b["history"][:4] == a["history"]
    assert a["revision"] == {"session_seq":1,"history_revision":3}
    assert b["revision"] == {"session_seq":2,"history_revision":4}
    assert b["terminal"]["receipt"]["predecessor"] == a["revision"]
    assert b["terminal"]["receipt"]["owner"] != a["terminal"]["receipt"]["owner"]
    files(c, True)
    print("E2D35_DURABLE_RESULT=" + json.dumps(dict(donor=kind, receiver="sqlite",
        all_first_pids_reaped_before_new_controller=True, subreaper_verified_no_descendants=True,
        adopted_reaped=[ar["adopted_reaped"], br["adopted_reaped"]], pids=[ar["pids"],br["pids"]],
        history=[4,6], restored_exact_previous_four=True, revision=[a["revision"],b["revision"]],
        same_receiver_inode=True, donor_and_sibling_unchanged=True,
        stable_record_and_baseline=True, opaque_fixture_pin=False,
        supervisor_supplied_terminal=False)), flush=True)

def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("earlier", type=Path, help="unchanged E2d30 controller.py")
    a.add_argument("elf", type=Path, nargs=4, metavar="ELF", help="Core, Modules libtest, reference, legacy")
    a.add_argument("--sdk-sha256", required=True, help="exact compiled E2d35 Modules libtest in build receipt")
    a.add_argument("--child", choices=("publish", "resume"))
    a.add_argument("--backend", choices=("jsonl", "sqlite"))
    a.add_argument("--root", type=Path)
    args = a.parse_args()
    if not __debug__:
        raise SystemExit("requires Python assertions enabled")
    os.umask(0o077)
    old = args.earlier.resolve(strict=True)
    p = previous(old)
    bins = [x.resolve(strict=True) for x in args.elf]
    assert re.fullmatch(r"[a-f0-9]{64}", args.sdk_sha256)
    assert tuple(map(p.digest, bins)) == (CORE, args.sdk_sha256, REFERENCE, LEGACY)
    if args.child:
        assert args.root and args.backend
        child(p, args.root.resolve(strict=True), args.child, args.backend, bins)
    else:
        assert not args.root and not args.backend
        with tempfile.TemporaryDirectory(prefix="proteus-e2d35-") as root:
            for kind in ("jsonl", "sqlite"):
                pair(p, p.mk(Path(root), kind), kind, old, bins, args.sdk_sha256)

if __name__ == "__main__":
    main()
