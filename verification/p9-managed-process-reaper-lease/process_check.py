"""Run actual extracted Desktop Process spawn/drop/reaper against a fixed child."""
import argparse
import fcntl
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--binary",required=True,type=Path)
p.add_argument("--scratch",required=True,type=Path)
a=p.parse_args()
exe=a.binary.resolve(strict=True)
scratch=a.scratch.resolve(strict=True)
assert min(shutil.disk_usage(x).free for x in (scratch,Path("/tmp")))>=2**31
with tempfile.TemporaryDirectory(prefix="process-lease-",dir=scratch) as raw:
    root=Path(raw)
    gen=root/".proteus-ui-generation-55555555-5555-4555-8555-555555555555"
    directory=gen/"fixture"; directory.mkdir(parents=True)
    lock=gen/".lease";lock.touch()
    (root/".proteus-ui-generation.lock").touch()
    (directory/"payload.txt").write_text("version A\n")
    proc=subprocess.Popen([str(exe),"owner",str(root)])
    def wait(name):
        end=time.monotonic()+4
        while not (root/name).is_file():
            assert time.monotonic()<end and proc.poll() is None,name
            time.sleep(.005)
    def exclusive():
        with lock.open("rb") as f:
            try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: return False
            return True
    try:
        wait("entered")
        assert not exclusive() and len(list(gen.glob(".launch-*")))==1
        (root/"drop-process").touch()
        wait("handles-dropped")
        assert not exclusive() and len(list(gen.glob(".launch-*")))==1
        wait("reaped")
        assert exclusive() and not list(gen.glob(".launch-*"))
        assert proc.wait(timeout=4)==0
    finally:
        (root/"drop-process").touch(exist_ok=True)
        try: proc.wait(timeout=8)
        except subprocess.TimeoutExpired: proc.terminate();proc.wait(timeout=3)
print(json.dumps({"production_spawn_stop_reaper":True,"managed_lock_before_drop":True,
    "both_handles_dropped_lock_still_held":True,"actual_wait_releases_lock_and_intent":True,
    "fixture_child_only":True,"desktop_ui_and_wire_protocol":False},indent=2))
