"""Link four exact parser unit tests, not the full package or a product worker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--source", type=Path, required=True, help="exact patched storage/session-storage")
p.add_argument("--receipt", type=Path, required=True, help="Modules E2d63 compiler-artifact JSONL")
p.add_argument("--rustc", type=Path, required=True)
a = p.parse_args()
h = hashlib.sha256()
for f in sorted(a.source.rglob("*")):
    assert not f.is_symlink()
    if f.is_file():
        h.update(str(f.relative_to(a.source)).encode() + b"\0")
        h.update(hashlib.sha256(f.read_bytes()).digest())
assert h.hexdigest() == "f5e6bff13c8a511707dd451a22f41d54ef1d5ccc0f12bf76ec084e04ddc14b08"

w = a.source / "src/service/handoff/cutover/installed_worker.rs"
obs = w.with_name("installed") / "observation.rs"
src = w.read_text()
o = obs.read_text()
t = (w.with_suffix("") / "tests.rs").read_text()

def section(text, first, last):
    start = text.index(first)
    return text[start:text.index(last, start)]

# Exact Rust definition/test sections. Do not pull in package install, device
# state, custody, SDK, process writer, or filesystem operations from production.
code = """\
#![allow(dead_code)]
use anyhow::{Context, Result, ensure};
use proteus_contracts::record_store::owner_resolution::{Backend, Init, Profile, ReadSeed, Sha256, VerifiedConfirmedProgress};
use std::{io::{BufRead, Cursor, Read}, path::PathBuf};
"""
code += section(o, "#[derive(Debug, PartialEq, Eq)]", "\nimpl InstalledSelection")
code += section(src, "const MAX_BOOTSTRAP_BYTES", "fn write_reply(")
code += section(src, "fn diagnostic_reply(", "/// The package entry point")
code += section(src, "fn read_expectation(", '#[cfg(feature = "private-installed-fixture")]\nfn read_bootstrap<')
code += section(src, "fn read_bootstrap_frame(", "struct Peer")
code += section(t, "fn fixture()", "#[test]\nfn installed_peer_requires")
start = t.index("#[test]\nfn installed_diagnosis_is_closed")
code += t[start:]

deps = {"proteus_contracts", "anyhow", "serde", "serde_json"}
externs = {}
for line in a.receipt.read_text().splitlines():
    item = json.loads(line)
    if item.get("reason") == "compiler-artifact" and item["target"]["name"] in deps:
        name = item["target"]["name"]
        assert name not in externs
        file, = (Path(f).resolve(strict=True) for f in item["filenames"] if f.endswith(".rlib"))
        externs[name] = file
assert set(externs) == deps
directory, = {file.parent for file in externs.values()}
assert a.rustc.resolve(strict=True).is_file()

with tempfile.TemporaryDirectory(prefix="proteus-e2d65-parser-") as name:
    root = Path(name)
    for d in (directory, root, a.source):
        if shutil.disk_usage(d).free < (2090 << 20):
            raise SystemExit("insufficient isolated parser scratch space")
    (root / "test.rs").write_text(
        "mod service { mod handoff { mod cutover {\n" + code + "\n} } }\n"
    )
    cmd = [a.rustc.resolve(), "--test", "--edition=2024", "--crate-name", "installed_parser_unit",
           "--out-dir", root, "-L", f"dependency={directory}", root / "test.rs"]
    for dep, file in sorted(externs.items()):
        cmd.extend(("--extern", f"{dep}={file}"))
    subprocess.run(cmd, check=True, env=dict(os.environ, TMPDIR=name))
    subprocess.run([root / "installed_parser_unit", "--test-threads=1"], check=True)
