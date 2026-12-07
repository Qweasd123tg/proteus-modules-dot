"""Make the small headless Rust oracle from exact Desktop git blobs (no network)."""
from hashlib import sha1
from pathlib import Path
import sys

PIN = 'f6edc7231940092f83b4f99b05ed24acb20cf3d2'
BLOBS = {
  "src/declarative/process.rs": "2c9f99b6d3898d2e942b2995fe26766f47e5b15f",
  "src/declarative/package.rs": "bd83db4ce772a7f348ec8dcef001a9238dbc834b",
  "src/declarative/protocol.rs": "9465c53d16608d813543966fd7fbaa74fdccb84c",
  "src/declarative/manifest.rs": "a676051d8a8896b4ba709e26e5837ace84a838f4",
  "src/declarative/badge_place.rs": "7134ca1d686465e41c2cef284289337012746b66",
  "src/catalog/install.rs": "72800322d7ffeb43969813ebb1f374c11414741b",
  "src/catalog/schema.rs": "e5ba31e67196bb59d403931c6f1b1acf2c69ee1a",
  "src/packages.rs": "d7d0285d882562c89e5201c4cb2425d250dc19aa",
  "src/catalog/mod.rs": "98da4136c0fd79e1232d2acaae87c660c786fba1"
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
add('declarative/manifest.rs',span('declarative/manifest.rs',1,598))
add('declarative/badge_place.rs',span('declarative/badge_place.rs',1,49))
add('declarative/protocol.rs',span('declarative/protocol.rs',16,66))
add('catalog/schema.rs',span('catalog/schema.rs',1,148))
add('catalog/mod.rs', '''
use std::path::PathBuf; use serde::{Deserialize, Serialize}; use schema::Kind;
pub mod schema; pub mod install;
mod build { use super::*;
pub(super) fn prepare(_: &Locations, _: &Source, _: &schema::Catalog, _: &schema::Entry) -> anyhow::Result<crate::packages::Contents> {
    unreachable!("the fixture has no source build")
} }
''',span('catalog/mod.rs',59,97),span('catalog/mod.rs',106,135),span('catalog/mod.rs',160,169))
add('catalog/install.rs','''
use std::path::Path; use anyhow::{Result, ensure}; use proteus_contracts::domain::ConfiguredMcpServerConfig;
use super::{Installed, Locations, Source, Target, key, schema::{self, Catalog, Entry, Kind}};
use crate::packages::Contents;
mod component { use super::*;
pub(super) fn prepare(_: &Locations, _: &Entry, _: &Contents) -> Result<Target> { unreachable!("not a backend component") }
}
mod plugin { pub(super) fn name(_: &str) -> anyhow::Result<String> { unreachable!("not an agent plugin") } }
''',span('catalog/install.rs',50,170),span('catalog/install.rs',285,304))

# Exact launch prefix: no GPUI nor JSONL transport from the rest of Process.
add('declarative/launch.rs', """
use std::os::unix::process::CommandExt;
use std::process::{Child,Command,Stdio};
use anyhow::{Context,Result};
pub fn spawn(extension:&super::manifest::Installed)->Result<Child> {
""",span('declarative/process.rs',200,228),"    Ok(child)\n}\n")
add('declarative/package.rs', "use std::path::Path;\nuse anyhow::{Result, ensure};\n", span('declarative/package.rs',49,66))
