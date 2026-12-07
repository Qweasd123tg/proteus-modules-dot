"""Make the small headless Rust oracle from exact Desktop git blobs (no network)."""
from hashlib import sha1
from pathlib import Path
import sys
import subprocess
import shutil
import tempfile

PIN = 'f6edc7231940092f83b4f99b05ed24acb20cf3d2'
BLOBS = {
  "src/main.rs": "7945bdbf003b6520f274ce355c31a6665b586e01",
  "src/declarative/mod.rs": "f1f4ba3c521b941d7ca31ae9ec02b1c57f01869c",
  "src/declarative/package.rs": "bd83db4ce772a7f348ec8dcef001a9238dbc834b",
  "src/catalog/install.rs": "72800322d7ffeb43969813ebb1f374c11414741b",
  "src/catalog/schema.rs": "e5ba31e67196bb59d403931c6f1b1acf2c69ee1a",
  "src/catalog/mod.rs": "98da4136c0fd79e1232d2acaae87c660c786fba1",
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
add('packages.rs', span('packages.rs',1,21),span('packages.rs',64,227),"""
impl Contents {
    pub fn zip(post_decode_folder: &Path) -> Result<Self> { Self::folder(post_decode_folder) }
    pub fn zip_bytes(_: &[u8]) -> Result<Self> { unreachable!("no ZIP decoder in this extracted binary") }
}
""")

add('declarative/badge_place.rs',span('declarative/badge_place.rs',1,49))
add('declarative/protocol.rs',span('declarative/protocol.rs',16,66))


PATCHED_HASHES = {'src/declarative/mod.rs': 'c31ac39e3869b731cc00b219a30e18a6d1aafa1435acc44eb34405031cf87e21', 'src/declarative/manifest.rs': 'fc9170424b4175ce6d9e87abcd731c8899a62e7708a5745bc16d1d122733bdae', 'src/declarative/managed_ui_writer.rs': '0ecc718439f96a6ba93dadaec7660a2e94870fc5a150e7b755aa56448e39f451', 'src/declarative/package.rs': 'a49835e31371a85cc54090b7d3d40ef7ee1ce0bf60be1e086cdf7ec9b9ee0dc1', 'src/catalog/install.rs': 'bf1de99c8cde1fa8152109117b702be238e7115726d13b60d09ed7e9082c51bc', 'src/ui/extensions/mod.rs': '1c0b8208fa5f9f9964a35db4b4e09277ef4d9327df80d1dbad4a3f4accf9bba1', 'src/ui/extensions/declarative/mod.rs': '2b9173fbce3b0d3f6df95c8525cff093cc94fae9285a3e9c3109224d6a328064', 'src/declarative/process.rs': '5528eba829d9587ef0cb71a6fa51b89c3c2c961148a68f2b04eebf9e0145d83a', 'src/declarative/process/launch_lease.rs': 'fc0be57417daf45f73434330ec6dc733986f55d7010bee4e7dbc1ad187d0c63f'}

here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=target.parent) as draft:
    draft = Path(draft)
    for name in [*PATCHED_HASHES,"src/main.rs"]:
        if not (checkout / name).exists(): # the only new file is added by writer.patch
            continue
        dest = draft / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(checkout / name, dest)
    for patch in ["discovery-base.patch","writer.patch","process-lease.patch"]:
        subprocess.run(["patch","--silent","--batch","--fuzz=0","-p1","-i",str(here/patch)],cwd=draft,check=True)
    from hashlib import sha256
    for name, digest in PATCHED_HASHES.items():
        if sha256((draft / name).read_bytes()).hexdigest()!=digest:
            raise SystemExit(f"patched source differs: {name}")
    subprocess.run(["patch","--silent","--batch","--fuzz=0","-p1","-i",str(here/"managed-entry.patch")],cwd=draft,check=True)
    for path, sha in {'src/main.rs': '01989c05899fb0707ebbaa4daa985a1f25f9886bc6b9b11580fa5cdc47fd828d', 'src/declarative/managed_entry.rs': '6c90acadba12f642f8008247a882ef1f8d41bb23268060af3980272bc5e3f61c', 'src/declarative/mod.rs': 'bfcb6bbe57b0d3f8a1cde31125f9582047ad53b75e16f92b29c423d9e8341f8d', 'src/declarative/managed_ui_writer.rs': '8f2a0d786a6971366f9788429b4d790ad1c3ceea283a9ee3eb3f0f8a2e629706', 'src/declarative/package.rs': 'e2425da74fe7a159da9e2d2b1a6d8dd7c5026db40840225ec81f4dd0bc6c4707', 'src/catalog/install.rs': '65cdbdf9a7701d856a0d5f8aec50b124441912bfceb1805ebcd78756869fc165'}.items():
        assert sha256((draft/path).read_bytes()).hexdigest()==sha,path
    add("declarative/managed_entry.rs",(draft/"src/declarative/managed_entry.rs").read_text())
    add("declarative/launch_lease.rs",(draft/"src/declarative/process/launch_lease.rs").read_text())
    full = (draft / "src/declarative/manifest.rs").read_text()
    add("declarative/manifest.rs", full.split('#[cfg(test)]\n#[path = "manifest_agent_instructions_tests.rs"]',1)[0])
    add("declarative/managed_ui_writer.rs",(draft/"src/declarative/managed_ui_writer.rs").read_text())
    package=(draft/"src/declarative/package.rs").read_text()
    add("declarative/package.rs",package.split("#[cfg(test)]\nmod tests",1)[0])
    install=(draft/"src/catalog/install.rs").read_text()
    add("catalog/install.rs", """
use std::path::Path; use anyhow::{Context as _, Result, ensure}; use proteus_contracts::domain::ConfiguredMcpServerConfig;
use super::{Installed, Locations, Source, Target, key, schema::{self, Catalog, Entry, Kind}};
use crate::{declarative::package::{UiDestination,publish_ui}, packages::Contents};
mod component { use super::*;
pub(super) fn prepare(_: &Locations, _: &Entry, _: &Contents) -> Result<Target> { unreachable!("not a backend component") }
}
mod plugin { pub(super) fn name(_: &str) -> anyhow::Result<String> { unreachable!("not an agent plugin") } }
""",install[install.index("/// Runs on a worker thread;"):install.index("/// Bind the prepared result")],
 install[install.index("/// Only immediate, receipted children"):install.index("#[cfg(test)]",install.index("/// Only immediate, receipted children"))] if "#[cfg(test)]" in install[install.index("/// Only immediate, receipted children"):] else install[install.index("/// Only immediate, receipted children"):])
add('catalog/schema.rs',span('catalog/schema.rs',1,261))
add('catalog/mod.rs', '''
use std::path::PathBuf; use serde::{Deserialize, Serialize}; use schema::Kind;
pub mod schema; pub mod install; mod skills {pub fn read(_: &std::path::Path,_: String,_:&std::collections::BTreeMap<String,String>)->anyhow::Result<super::schema::Catalog>{unreachable!("index required")} }
mod build { use super::*;
pub(super) fn prepare(_: &Locations, _: &Source, _: &schema::Catalog, _: &schema::Entry) -> anyhow::Result<crate::packages::Contents> {
    unreachable!("the fixture has no source build")
} }
''',span('catalog/mod.rs',59,97),span('catalog/mod.rs',106,135),span('catalog/mod.rs',160,169))
# Exact launch prefix: no GPUI nor JSONL transport from the rest of Process.
add('declarative/launch.rs', """
use std::os::unix::process::CommandExt;
use std::process::{Child,Command,Stdio};
use anyhow::{Context,Result};
pub fn spawn(extension:&super::manifest::Installed)->Result<Child> {
""",span('declarative/process.rs',200,228),"    Ok(child)\n}\n")
