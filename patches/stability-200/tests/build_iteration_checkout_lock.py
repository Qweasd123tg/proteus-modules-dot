#!/usr/bin/env python3
"""Pair exact benchmark runners with isolated Git projects and stub toolchains."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

FAKE = r'''
import os
from pathlib import Path
import sys
import time
base = Path(os.environ['TEST_BASE'])
role = os.environ['TEST_ROLE']
if '-V' in sys.argv or '-Vv' in sys.argv:
    print('fixture toolchain')
    sys.exit(0)
counter = base / (role + '-count')
n = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(n))
if role == 'first' and n == 1:
    (base / 'warmup').touch()
    while not (base / 'release').exists():
        time.sleep(0.01)
    (base / 'warmup-saw').write_bytes(Path('src.rs').read_bytes())
if role == 'second' and n == 3:
    (base / 'second-edit').touch()
    while not (base / 'release-second').exists():
        time.sleep(0.01)
'''

def until(pred):
    deadline = time.monotonic() + 8
    while not pred():
        if time.monotonic() > deadline:
            raise AssertionError("fixture timeout")
        time.sleep(0.01)

def run(runner, patched):
    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        project = base / "checkout"
        project.mkdir()
        source = project / "src.rs"
        source.write_text("base marker\n")
        (project / "Cargo.toml").write_text("[workspace]\n")
        (project / "Cargo.lock").write_text("version = 4\n")
        subprocess.run(["git", "init", "-q", project], check=True)
        subprocess.run(["git", "-C", project, "add", "."], check=True)
        subprocess.run(["git", "-C", project, "-c", "user.name=Test", "-c",
                        "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
        fake_bin = base / "bin"
        fake_bin.mkdir()
        for a in ("cargo", "rustc"):
            path = fake_bin / a
            path.write_text(f"#!{sys.executable}\n"+FAKE)
            path.chmod(0o755)
        env = {**os.environ, "TEST_BASE": raw, "PATH": str(fake_bin)+os.pathsep+os.environ["PATH"]}

        def start(role):
            return subprocess.Popen([sys.executable, runner, "--project", project, "--output", base/role,
                                    "--edit-file", "src.rs", "--old", "base", "--new", role, "--repeats", "1"],
                                    env={**env, "TEST_ROLE": role}, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE)
        first = second = None
        try:
            first = start("first")
            until(lambda: (base / "warmup").exists())
            second = start("second")
            until(lambda: (base / "second-edit").exists() or second.poll() is not None)
            if patched:
                out, err = second.communicate(timeout=8)
                assert second.returncode != 0 and "another build benchmark" in err, (out, err)
                assert not (base / "second").exists()
            else:
                assert (base / "second-edit").exists(), second.communicate(timeout=2)
            (base / "release").touch()
            until(lambda: (base / "warmup-saw").exists() and (base / "warmup-saw").stat().st_size)
            saw = (base / "warmup-saw").read_text()
            assert saw == ("base marker\n" if patched else "second marker\n"), saw
            out, err = first.communicate(timeout=8)
            if patched:
                assert first.returncode == 0, (out, err)
                assert json.loads((base / "first/report.json").read_text())["status"] == "complete"
            else:
                assert first.returncode != 0 and "source changed externally before repeat" in err, (out, err)
                (base / "release-second").touch()
                out, err = second.communicate(timeout=8)
                assert second.returncode == 0, (out, err)
            assert source.read_text() == "base marker\n"
            if patched:
                # Once the first process exits the next one can use the same checkout.
                (base / "release-second").touch()
                with start("second") as retry:
                    out, err = retry.communicate(timeout=8)
                    assert retry.returncode == 0, (out, err)
                assert source.read_text() == "base marker\n"
        finally:
            for name in ("release", "release-second"):
                (base / name).touch()
            for child in (first, second):
                if child is not None and child.poll() is None:
                    child.communicate(timeout=8)

if __name__ == "__main__":
    run(sys.argv[1], False)
    run(sys.argv[2], True)
    print("2/2 independent checkout cases: overlapping warmup sees edit before; rejected before touching output after; retry succeeds")
