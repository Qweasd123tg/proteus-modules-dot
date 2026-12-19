#!/usr/bin/env python3
"""Before/after fixture for source restoration when build exhausts free space."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ENTRY = r'''
import errno, os, runpy, sys
from pathlib import Path
path = Path(os.environ["TEST_FULL"])
real = os.fsync
def fsync(fd):
    if path.exists() and ".proteus-build-edit-" in os.readlink(f"/proc/self/fd/{fd}"):
        raise OSError(errno.ENOSPC, "fixture: no space for another source copy")
    return real(fd)
os.fsync = fsync
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
BIN = r'''
from pathlib import Path
import os, sys
if "-Vv" in sys.argv or "-V" in sys.argv:
    print("fixture")
elif Path("src.rs").read_text() == "edited\n":
    marker = Path(os.environ["TEST_FULL"])
    marker.touch()
    if os.environ.get("TEST_EXTERNAL") == "1":
        Path("src.rs").write_text("external save\n")
'''

def check(runner, fixed, external=False):
    with tempfile.TemporaryDirectory(prefix="build-restore-case-") as directory:
        p = Path(directory)
        project = p / "project"
        project.mkdir()
        (project / "Cargo.toml").write_text("[workspace]\n")
        (project / "Cargo.lock").write_text("version = 4\n")
        source = project / "src.rs"
        source.write_text("original\n")
        subprocess.run(["git", "init", "-q", project], check=True)
        subprocess.run(["git", "-C", project, "add", "."], check=True)
        subprocess.run(["git", "-C", project, "-c", "user.name=Fixture", "-c",
                        "user.email=fixture@example.invalid", "commit", "-qm", "fixture"], check=True)
        bin_dir = p / "bin"
        bin_dir.mkdir()
        for name in ("cargo", "rustc"):
            stub = bin_dir / name
            stub.write_text(f"#!{sys.executable}\n" + BIN)
            stub.chmod(0o755)
        destination = p / "report"
        child = subprocess.run([sys.executable, "-B", "-c", ENTRY, runner,
                                "--project", project, "--output", destination,
                                "--edit-file", "src.rs", "--old", "original",
                                "--new", "edited", "--repeats", "1"],
                               env={**os.environ, "PATH": str(bin_dir)+os.pathsep+os.environ["PATH"],
                                    "TEST_FULL": str(p/"full"), "TEST_EXTERNAL": str(int(external))},
                               text=True, capture_output=True, timeout=15)
        assert (p/"full").exists()  # Edit actually observed by the build.
        assert (destination/"source.original").read_text() == "original\n"
        report = json.loads((destination/"report.json").read_text())
        if external:
            assert child.returncode != 0 and "edited source changed externally" in child.stderr, child
            assert report["status"] == "failed" and source.read_text() == "external save\n"
        elif fixed:
            assert child.returncode == 0, child
            assert report["status"] == "complete" and source.read_text() == "original\n"
        else:
            assert child.returncode != 0 and "no space for another source copy" in child.stderr, child
            assert report["status"] == "failed" and source.read_text() == "edited\n"
        assert not list(project.glob(".proteus-build-edit-*"))

if __name__ == "__main__":
    check(sys.argv[1], False)
    check(sys.argv[2], True)
    check(sys.argv[2], True, external=True)
    print("3/3: late ENOSPC old leaves edit; new restores bytes; external edit is preserved")
