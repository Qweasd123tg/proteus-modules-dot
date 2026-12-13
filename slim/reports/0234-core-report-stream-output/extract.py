"""Prepare the exact Unix report fixture from a pristine or patched Core checkout."""
import hashlib
from pathlib import Path
import sys

here=Path(__file__).resolve().parent
repo,side,out=Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]).resolve()
if side not in ('before','after'):
    raise SystemExit('use: python3 extract.py /path/to/Core before|after /new/output-directory')
expected={name:sha for sha,name in (line.split('  ') for line in (here/(side+'.sha256')).read_text().splitlines())}
files={}
def put(name,data):
    relative=name+'.rs'
    raw=data.encode()
    if hashlib.sha256(raw).hexdigest()!=expected[relative]:
        raise SystemExit(f'unexpected source for {relative}')
    files[relative]=raw

def cut(t,left='',right=None):
    i=t.index(left) if left else 0
    return t[i:t.index(right,i) if right else len(t)]

def source(name):
    return (repo/'crates/proteus-core/src'/(name+'.rs')).read_text()

put('lib',(here/'fixture.rs').read_text())
for file in ('json_size','resource_fifo','digest_hex','standalone_operations/reports','standalone_operations/reports/artifact'):
 put(file,source(file))
put('aggregate_execution','use std::{fs,os::unix::fs::PermissionsExt,path::Path};\nuse anyhow::{Context,Result,ensure};\n'+cut(source('aggregate_execution'),'pub(crate) fn private_permissions','impl EventStore {'))
put('reference',cut(source('core/config/reference'),'use std::path', 'pub fn config_selection('))
ops=source('standalone_operations')
put('error',cut(ops,'#[derive(Debug)]\n#[cfg_attr(not(unix)', '#[cfg(not(unix))]')+cut(ops,'    impl From<anyhow::Error>','    pub(crate) async fn submit('))
put('paths',cut(ops,'    pub(super) fn resolve_root(').rstrip().removesuffix('}'))
body=source('standalone_operations/reports/tests').split('#[tokio::test]\n#[ignore')[0]
assert 'fn staging_drop_and_competing_publications' in body
body=body.replace('use crate::core::AppConfig;','')
put('standalone_operations/reports/tests',body+'\n#[path="oracle.rs"] mod oracle;\n')
monitor='(s.rows.len(),s.rows.capacity())' if side=='before' else 'match &s.output {Some(Output::Collect(v))=>(v.len(),v.capacity()), _=>(0,0)}'
put('standalone_operations/reports/oracle',(here/'oracle.rs').read_text()+'\nfn held(s:&ReportStream)->(usize,usize){'+monitor+'}\n')
if set(files)!=set(expected):
    raise SystemExit('fixture source list mismatch')
out.mkdir(exist_ok=False,parents=True)
for name,data in files.items():
    p=out/'src'/name
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_bytes(data)
import json
contracts=json.dumps(str(repo/'crates/proteus-contracts'))
(out/'Cargo.toml').write_text('''[package]
name = "execution-report-fixture"
version = "0.0.0"
edition = "2024"

[dependencies]
anyhow = "1"
futures-util = "0.3"
libc = "0.2"
ring = "0.17"
serde = { version="1", features=["derive"] }
serde_json = "1"
tempfile = "3"
tokio = { version="1", features=["macros","rt-multi-thread","sync","time"] }
uuid = { version="1", features=["serde","v4"] }
proteus-contracts = { path='''+contracts+''' }
''')
print(side, len(files), 'files verified')
