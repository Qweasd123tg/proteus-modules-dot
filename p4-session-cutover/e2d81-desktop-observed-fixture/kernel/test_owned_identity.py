"""Only our own three nested Python children; no Desktop, Core or data."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from owned_identity import Sample

LEAF = """import pathlib, time
while not pathlib.Path('stop').exists():
    time.sleep(.01)
"""
HELPER = """import pathlib, subprocess, sys
p=subprocess.Popen([sys.executable, '-IB', '-c', sys.argv[1]])
pathlib.Path('ready').write_text(str(p.pid))
raise SystemExit(p.wait())
"""
DESKTOP = """import pathlib, subprocess, sys
p=subprocess.Popen([sys.executable, '-IB', '-c', sys.argv[1], sys.argv[2]])
pathlib.Path('helper').write_text(str(p.pid))
raise SystemExit(p.wait())
"""

class Proc(unittest.TestCase):
    def test_three_exact_live_executables_then_pidfd_exit(self):
        exe = Path(sys.executable).resolve()
        with exe.open('rb') as f:
            pin = hashlib.file_digest(f,'sha256').hexdigest()
        with tempfile.TemporaryDirectory(prefix='proteus-e81-identity-') as tmp:
            p=Path(tmp)
            child=subprocess.Popen([str(exe),'-IB','-c',DESKTOP,HELPER,LEAF],cwd=p)
            try:
                end=time.monotonic()+3
                while not (p/'ready').exists() or not (p/'helper').exists():
                    self.assertLess(time.monotonic(),end)
                    time.sleep(.01)
                pid=int((p/'helper').read_text())
                core_pid=int((p/'ready').read_text())
                with self.assertRaises(RuntimeError):
                    Sample(child,pid,exe,'0'*64,exe,pin)
                with self.assertRaises(RuntimeError):
                    Sample(child,child.pid,exe,pin,exe,pin)
                with Sample(child,pid,exe,pin,exe,pin,reported_core_pid=core_pid) as sample:
                    details=sample.snapshot()
                    self.assertEqual(details['desktop']['pid'],child.pid)
                    self.assertEqual(details['helper']['pid'],pid)
                    self.assertEqual(len({details[k]['pid'] for k in ('desktop','helper','core')}),3)
                    self.assertEqual(details['core_sha256'],pin)
                    self.assertEqual(details['core']['pid'],core_pid)
                    self.assertFalse(sample.exited())
                    (p/'stop').touch()
                    self.assertEqual(child.wait(timeout=3),0)
                    self.assertTrue(sample.exited())
            finally:
                (p/'stop').touch()
                child.wait(timeout=3)

if __name__=='__main__':
    unittest.main(verbosity=2)
