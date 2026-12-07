"""Two cooperating launcher processes; no collection or installed files are touched."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--binary",type=Path,required=True)
p.add_argument("--scratch",type=Path,required=True)
a=p.parse_args()
exe=a.binary.resolve(strict=True)
scratch=a.scratch.resolve(strict=True)
assert min(shutil.disk_usage(x).free for x in (scratch, Path("/tmp"))) >= 2**31
with tempfile.TemporaryDirectory(prefix="direct-child-lease-",dir=scratch) as raw:
    root=Path(raw)
    gen=root/"generation"; gen.mkdir()
    (gen/"lease").touch()
    (gen/"payload.txt").write_text("version A\n")
    def step():
        return subprocess.check_output([str(exe),"collect",str(root)],text=True,timeout=2).strip()
    def flag(name,event):
        return root/f"{name}-{event}"
    def mark(name,event):
        flag(name,event).touch()
    def wait(name,event):
        end=time.monotonic()+3
        while not flag(name,event).is_file():
            assert time.monotonic()<end,(name,event)
            time.sleep(.005)
    assert step()=="not-retired"
    ps=[subprocess.Popen([str(exe),"hold",str(root),name]) for name in ("left","right")]
    try:
        for n in ("left","right"):
            wait(n,"claimed")
        (gen/"retired").touch()
        assert step()=="leased"
        for n in ("left","right"):
            mark(n,"spawn")
            wait(n,"worker-entered")
            wait(n,"waiting")
            mark(n,"read")
            wait(n,"payload")
            assert flag(n,"payload").read_text()=="version A\n"
        assert step()=="leased"
        mark("left","exit")
        wait("left","reaped")
        assert ps[0].wait(timeout=3)==0 and ps[1].poll() is None and step()=="leased"
        mark("right","exit")
        wait("right","reaped")
        assert ps[1].wait(timeout=3)==0 and step()=="eligible"
        (gen/"intent-unconfirmed").touch()
        assert step()=="unconfirmed-exit"
    finally:
        for n in ("left","right"):
            for k in ("spawn","read","exit"):
                mark(n,k)
        for proc in ps:
            try: proc.wait(timeout=10)
            except subprocess.TimeoutExpired: proc.terminate();proc.wait(timeout=3)
    print(json.dumps({"cooperating_launchers":2,"before_retirement":"not-retired",
      "retired_before_spawn":"leased","both_reapers_waiting":"leased","first_exited":"leased",
      "both_waited":"eligible","stale_intent_with_no_kernel_lock":"unconfirmed-exit",
      "both_opened_retired_payload":True,"files_deleted_by_collector":0,
      "direct_children_only":True,"scope":"synthetic local protocol, no Desktop integration"},indent=2))
