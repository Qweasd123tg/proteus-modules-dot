#!/usr/bin/env python3
"""Stage and execute one independently pinned synthetic Markdown fixture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

PIN = "f810494c64b658333c33f3bcc50181e1c7ec3a16"
ELF = "ea023b2c4cc2c66d6d9b0a35b68e0869da5eac8a2fa6c7c014f7d9415061f606"
MANIFEST = "1f98ac0f7ca5b6e521916e769bb7633da125e1054e63baa94ac894802e46fe43"

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--extensions", type=Path, required=True)
p.add_argument("--markdown-elf", type=Path, required=True)
p.add_argument("--scratch", type=Path, required=True)
a = p.parse_args()
src, worker, scratch = (v.resolve(strict=True) for v in (a.extensions, a.markdown_elf, a.scratch))
assert subprocess.check_output(["git", "-C", str(src), "rev-parse", "HEAD"], text=True).strip() == PIN
subprocess.run(["git", "-C", str(src), "diff", "--quiet", "HEAD", "--"], check=True)
assert sha(worker) == ELF
pack = runpy.run_path(str(src / "package.py"))
with tempfile.TemporaryDirectory(prefix="markdown-package-proof-", dir=scratch) as temp:
    root = Path(temp)
    packages = root / "ok/share/extensions"
    packages.mkdir(parents=True)
    (root / "tmp").mkdir()
    (root / "home").mkdir()
    installed = packages / "markdown-render"
    pack["stage_package"](src / "packages/markdown-render", installed, (worker, "bin/markdown-render"))
    assert sha(installed / "extension.json") == MANIFEST
    assert sha(installed / "bin/markdown-render") == ELF
    run = [sys.executable, "-I", "-B", str(src / "tests/wire.py")]
    env = {"PATH": os.defpath, "HOME": str(root / "home"), "TMPDIR": str(root / "tmp")}
    out = subprocess.run([*run, "--packages", str(packages), "--wire"],
                         env=env, cwd=root, check=True, capture_output=True, text=True, timeout=30)
    assert not out.stderr
    views = [json.loads(line)["view"] for line in out.stdout.splitlines() if line.strip()]
    assert views == ["content", "preview"], views
    negative = root / "negative/share/extensions/markdown-render"
    shutil.copytree(installed, negative)
    (negative / "wrong-bin").mkdir()
    (negative / "bin/markdown-render").rename(negative / "wrong-bin/markdown-render")
    fail = subprocess.run([*run, "--packages", str(negative.parent), "--wire"],
                          env=env, cwd=root, capture_output=True, text=True, timeout=15)
    assert fail.returncode != 0 and "missing executable bin/markdown-render" in fail.stderr + fail.stdout
    print(json.dumps({"views": views, "mislocated_executable_rejected": True, "worker_sha256": ELF}, indent=2))
