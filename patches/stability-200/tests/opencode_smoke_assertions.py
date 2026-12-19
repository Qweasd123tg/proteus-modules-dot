"""Test Python assertion guard without running Cargo, tmux, a model or a real client."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

before, after = [Path(path) for path in sys.argv[1:3]]
for script in (before, after):
    text = script.read_text(encoding="utf-8")
    assert "assert " in text and compile(text, str(script), "exec", optimize=0) is not None

with tempfile.TemporaryDirectory(prefix="proteus-smoke-assertions-") as directory:
    root = Path(directory)
    marker = root / "observed-cargo"
    fake, tmp = root / "fake", root / "tmp"
    fake.mkdir()
    tmp.mkdir()
    (fake / "tmux").write_text("#!/bin/sh\nexit 17\n")
    (fake / "cargo").write_text('#!/bin/sh\n: > "$TEST_CARGO_MARKER"\nexit 17\n')
    for command in fake.iterdir():
        command.chmod(0o755)
    for mode in ("plain", "flag", "env"):
        for version, source in (("before", before), ("after", after)):
            marker.unlink(missing_ok=True)
            script = root/version/"scripts/opencode/test_frontend.py"
            script.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, script)
            env = {"PATH": str(fake)+":/usr/bin:/bin", "TMPDIR": str(tmp),
                   "TEST_CARGO_MARKER": str(marker), "HOME": str(root)}
            if mode == "env":
                env["PYTHONOPTIMIZE"] = "1"
            command = [sys.executable, "-B", *(["-O"] if mode == "flag" else []),
                       str(script), "--client", str(root/"never-used")]
            proc = subprocess.run(command, env=env, capture_output=True, encoding="utf-8", timeout=10)
            blocked = mode != "plain" and version == "after"
            assert marker.exists() != blocked, (mode, version, proc.stderr)
            assert proc.returncode == (2 if blocked else 1), (mode, version, proc.stderr)
            assert ("without -O or PYTHONOPTIMIZE" in proc.stderr) == blocked
            assert not list(tmp.iterdir())
            print(mode, version, "early refusal" if blocked else "reached harmless Cargo sentinel")
