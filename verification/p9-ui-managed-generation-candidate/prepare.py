"""Make the small headless Rust oracle from exact Desktop git blobs (no network)."""
from hashlib import sha1
from pathlib import Path
import sys
import subprocess
import shutil
import tempfile

PIN = 'f6edc7231940092f83b4f99b05ed24acb20cf3d2'
BLOBS = {
  "src/declarative/process.rs": "2c9f99b6d3898d2e942b2995fe26766f47e5b15f",
  "src/declarative/mod.rs": "f1f4ba3c521b941d7ca31ae9ec02b1c57f01869c",
  "src/declarative/protocol.rs": "9465c53d16608d813543966fd7fbaa74fdccb84c",
  "src/declarative/manifest.rs": "a676051d8a8896b4ba709e26e5837ace84a838f4",
  "src/declarative/badge_place.rs": "7134ca1d686465e41c2cef284289337012746b66",
  "src/packages.rs": "d7d0285d882562c89e5201c4cb2425d250dc19aa"
}
checkout, target = map(Path, sys.argv[1:3])
target.mkdir(exist_ok=False, parents=True)
files = {}
for name, expected in BLOBS.items():
    raw = (checkout / name).read_bytes()
    if sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest() != expected:
        raise SystemExit(f'unexpected Desktop source: {name}')
    files[name.removeprefix('src/')] = raw.decode().splitlines(keepends=True)
def add(name, *parts):
    f = target / name
    f.parent.mkdir(exist_ok=True, parents=True)
    f.write_text(''.join(parts))
def span(path, first, last):
    return ''.join(files[path][first-1:last])
add('main.rs', (Path(__file__).with_name('oracle.rs')).read_text())
add('packages.rs', span('packages.rs',1,21),span('packages.rs',64,227))

add('declarative/badge_place.rs',span('declarative/badge_place.rs',1,49))
add('declarative/protocol.rs',span('declarative/protocol.rs',16,66))


PATCHED_HASHES = {'mod.rs': '8493d508b1031ad0dc95fe4081c68680afc395f8897ab742545b0c708aa2de6e', 'manifest.rs': '33db3e1c407eb41ae6f28b5561083824e9068682acfcd8184b5c5e4b6bad3d89', 'managed_generation_candidate.rs': '9caa58bcce715202d01a9da4b6a85542e23da0e4648202d602e3ce7fa161700e'}
# Apply the actual patch only to this synthetic, private checkout.
here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=target.parent) as draft:
    draft = Path(draft)
    module = draft / "src/declarative"
    module.mkdir(parents=True)
    for name in ["mod.rs", "manifest.rs"]:
        shutil.copy2(checkout / "src/declarative" / name, module / name)
    subprocess.run(["patch","--silent","--batch","--fuzz=0","-p1","-i", str(here/"candidate.patch")], cwd=draft, check=True)
    from hashlib import sha256
    for name, digest in PATCHED_HASHES.items():
        if sha256((module / name).read_bytes()).hexdigest()!=digest:
            raise SystemExit(f"patched source differs: {name}")
    candidate = (module / "managed_generation_candidate.rs").read_text()
    manifest = (module / "manifest.rs").read_text().split("pub(super) fn load_candidate_for_runtime",1)[1]
    add("declarative/managed_generation_candidate.rs",candidate)
    add("declarative/manifest.rs",span("declarative/manifest.rs",1,598),"\npub(super) fn load_candidate_for_runtime", manifest)
add('declarative/launch.rs', """
use std::os::unix::process::CommandExt;
use std::process::{Child,Command,Stdio};
use anyhow::{Context,Result};
pub fn spawn(extension:&super::manifest::Installed)->Result<Child> {
""",span('declarative/process.rs',200,228),"    Ok(child)\n}\n")
