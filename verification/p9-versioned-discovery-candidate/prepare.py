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
  "src/ui/extensions/mod.rs": "ee15aed90bc1dfbb04e8d16f8f6424a720d6ff18",
  "src/ui/extensions/declarative/mod.rs": "f8891bb81dc8841827e0826ab3669cc9de8d6f01",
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


PATCHED_HASHES = {'src/declarative/manifest.rs': '916697b49190525c8dd3a8423c20dbcc0db8b4a15b6f3b8ba119c583c37a3c1a', 'src/ui/extensions/mod.rs': '1c0b8208fa5f9f9964a35db4b4e09277ef4d9327df80d1dbad4a3f4accf9bba1', 'src/ui/extensions/declarative/mod.rs': '2b9173fbce3b0d3f6df95c8525cff093cc94fae9285a3e9c3109224d6a328064'}

here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=target.parent) as draft:
    draft = Path(draft)
    for name in PATCHED_HASHES:
        dest = draft / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(checkout / name, dest)
    subprocess.run(["patch","--silent","--batch","--fuzz=0","-p1","-i",str(here/"discovery.patch")],cwd=draft,check=True)
    from hashlib import sha256
    for name, digest in PATCHED_HASHES.items():
        if sha256((draft / name).read_bytes()).hexdigest()!=digest:
            raise SystemExit(f"patched source differs: {name}")
    full = (draft / "src/declarative/manifest.rs").read_text()
    main, tests = full.split('#[cfg(test)]\n#[path = "manifest_agent_instructions_tests.rs"]',1)
    added = tests.split("    #[cfg(unix)]\n    #[test]\n    fn versioned_user_discovery",1)[1]
    stock_write = tests[tests.index("    fn write(root:"):].split("\n    #[test]",1)[0]
    add("declarative/manifest.rs",main,
        "\n#[cfg(test)] mod tests {use super::*;\n",stock_write,
        "\n    #[cfg(unix)]\n    #[test]\n    fn versioned_user_discovery",added)

add("declarative/publisher_fixture.rs",(here/"publisher-fixture.rs").read_text())
add('declarative/launch.rs', """
use std::os::unix::process::CommandExt;
use std::process::{Child,Command,Stdio};
use anyhow::{Context,Result};
pub fn spawn(extension:&super::manifest::Installed)->Result<Child> {
""",span('declarative/process.rs',200,228),"    Ok(child)\n}\n")
