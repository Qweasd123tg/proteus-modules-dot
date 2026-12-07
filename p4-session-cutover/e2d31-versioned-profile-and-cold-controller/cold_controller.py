"""E2d31 test only: two independent Python controller lifetimes plus two native process generations."""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve()
REUSE = "4a460d57269c4557bd4d9601aebe42d166087ed847436e9997364290b74fddf6"
EXACT = (
    "3f6b5e07d93b62289148b5ebf4362eb991254eb6993c111f0839e7b0cb4ac72f",
    "3ac23ccf166797de65eec8968e6996ea0151c6bb16fce88bb093159cb02d62b9",
    "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199",
)
FILES = ("publication.json", "baseline.json", "expected-terminal.json")

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def read_previous(path):
    assert sha(path) == REUSE
    spec = importlib.util.spec_from_file_location("previous", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.signal = signal   # provide the E2d30 timeout-handler import
    return module

def write_once(p, data):
    with p.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def sync_folder(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def label(p, root, phase):
    return p.record(root/phase, "controller-proof.json")

def private_custody(root):
    return root/"temp"/"custody"

def child(p, root, phase, kind, bins, pin):
    c = private_custody(root)
    if phase == "resume":
        assert not any(c.iterdir()), "cannot resume from stale in-process custody"
        box = root/"supervisor-store"
        assert sha(box/"pin.json") == pin
        pinned = p.record(box, "pin.json")
        assert set(pinned) == set(FILES)
        for name in FILES:
            write_once(c/name, base64.b64decode(pinned[name], validate=True))
            p.record(c, name)
        sync_folder(c)
    turn = p.phase(root, phase, kind, bins)
    p.create(root/phase/"controller-proof.json", dict(controller=os.getpid(), **turn))

def fresh(root, phase, kind, path, bins, pin, p):
    cmd = [sys.executable, "-I", "-B", str(HERE), str(path), *map(str, bins),
           "--child",phase,"--root",str(root),"--backend",kind]
    if pin:
        cmd += ["--pin",pin]
    with subprocess.Popen(cmd, env={"PATH":"/usr/bin:/bin"}, cwd=root) as proc:
        assert proc.wait(timeout=115) == 0
        pid = proc.pid
    row = label(p, root, phase)
    assert row["controller"] == pid
    p.reaped(pid, row["app"], row["worker"])
    return row

def pair(p, root, kind, path, bins):
    p.mk(root,"home")
    c = p.mk(p.mk(root,"temp"),"custody")
    box = p.mk(root,"supervisor-store")   # not part of either controller's working/IPC dir
    first = fresh(root,"publish",kind,path,bins,None,p)
    old = first["proof"]
    assert first["boot"]["launch"]["expected_head"]["state"]=="sealed_base"
    assert len(old["history"])==old["messages"]==4
    assert old["revision"]=={"session_seq":1,"history_revision":3}
    assert old["terminal"]["receipt"]["current"]==old["revision"]
    stable = p.witness_state(root,c,first["boot"]["launch"])
    p.create(c/"expected-terminal.json",old["terminal"])
    # The supervisor accepts the original native publication only in its own isolated test.
    # It retains its independently pinned digest; neither app receipts nor UUIDs grant writes.
    packed = {}
    for name in FILES:
        p.record(c,name)
        packed[name]=base64.b64encode((c/name).read_bytes()).decode("ascii")
    p.create(box/"pin.json",packed)
    sync_folder(box)
    pin = sha(box/"pin.json")
    for name in FILES:
        (c/name).unlink()
    sync_folder(c)
    assert not any(c.iterdir())
    second = fresh(root,"resume",kind,path,bins,pin,p)
    assert sha(box/"pin.json")==pin
    assert all(base64.b64encode((c/name).read_bytes()).decode("ascii")==packed[name] for name in FILES)
    new = second["proof"]
    a,b = first["boot"]["launch"],second["boot"]["launch"]
    assert all(a[k]==b[k] for k in ("binding","base_seal_sha256"))
    assert b["expected_head"]=={"state":"terminal","receipt":old["terminal"]["receipt"]}
    assert second["boot"]["seed"]["seed"]["conversation"]["messages"]==old["history"]
    assert new["history"][:4]==old["history"] and len(new["history"])==6
    assert new["revision"]=={"session_seq":2,"history_revision":4}
    assert new["terminal"]["receipt"]["predecessor"]==old["revision"]
    assert new["terminal"]["receipt"]["owner"]!=old["terminal"]["receipt"]["owner"]
    assert stable==p.witness_state(root,c,b)
    pids=[[q[k] for k in ("controller","app","worker")] for q in (first,second)]
    assert len(set(sum(pids,[])))==6
    print("E2D31_COLD_RESULT="+json.dumps(dict(donor=kind,receiver="sqlite",pids=pids,
          controller_core_worker_reaped_before_restart=True,seed_matches_all_four=True,
          history=[4,6],revision=[old["revision"],new["revision"]],same_receiver_inode=True,
          donor_and_neighbor_unchanged=True,original_fixture_pin_restored=True)),flush=True)

def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("earlier",type=Path,help="E2d30 controller.py")
    args.add_argument("bins",type=Path,nargs=4,metavar="ELF")
    args.add_argument("--child",choices=("publish","resume"))
    args.add_argument("--root",type=Path)
    args.add_argument("--backend",choices=("jsonl","sqlite"))
    args.add_argument("--pin")
    a=args.parse_args()
    if not __debug__:
        raise SystemExit("requires Python assertions")
    os.umask(0o077)
    previous=a.earlier.resolve(strict=True)
    p=read_previous(previous)
    bins=[s.resolve(strict=True) for s in a.bins]
    if a.child:
        assert a.root and a.backend and bool(a.pin)==(a.child=="resume")
        child(p,a.root.resolve(strict=True),a.child,a.backend,bins,a.pin)
    else:
        assert not (a.root or a.backend or a.pin)
        assert tuple(map(sha,bins))==EXACT
        with tempfile.TemporaryDirectory(prefix="proteus-e2d31-") as root:
            for kind in ("jsonl","sqlite"):
                pair(p,p.mk(Path(root),kind),kind,previous,bins)

if __name__=="__main__":
    main()
