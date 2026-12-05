#!/usr/bin/env python3
from pathlib import Path
import hashlib, sys
p, dest = Path(sys.argv[1]), Path(sys.argv[2])
src = (p/'crates/proteus-core/src/local_aggregate_lab/provider.rs').read_bytes()
assert hashlib.sha256(src).hexdigest() == 'b74906fafc992227ec612d42f73dfac12299ff71f59795f3921f68ad76a725b4'
assert hashlib.sha256((p/'crates/proteus-core/src/bin/local_aggregate.rs').read_bytes()).hexdigest() == '6a87bffd91534f417eabe7ef5879dbd1feb620b50158ff0b35df36a8160fc099'
s=src.decode().split('#[derive(Clone, Copy, ValueEnum)]',1)[1].split('pub(super) async fn invoke(',1)[0]
at='        batch.validate()?;\n'
assert s.count(at)==1
out='''// NON-SHIPPABLE 05g fault-injection fixture. NEVER install/run against user data.
// All non-child actions delegate to the unmodified pinned 05f Core.
fn main() -> anyhow::Result<()> {
    let argv: Vec<_> = std::env::args_os().collect();
    if let [_, mode] = argv.as_slice() {
        if let Some(selected) = child::Implementation::from_child_argument(mode) {
            return child::serve(selected);
        }
    }
    proteus_core::local_aggregate_lab::main()
}

mod child {
use anyhow::{Result, ensure};
use clap::ValueEnum;
use proteus_contracts::{
    aggregate_lab::{AUTHORITY, AggregateBatch, CONTRACT_VERSION, FEATURE, METHOD, MODULE_ID, SLOT},
    contracts::{ProcessComponentExportInitialize, ProcessComponentExportManifest},
    record_store::AggregateResult,
};
use proteus_module_sdk::{Export, hosts::HostBridge};
use serde_json::{Value, json};

#[derive(Clone, Copy, ValueEnum)]'''+s.replace(at,at+'        fixture_park(self.0, method, &batch)?;\n')+'''
// No global writable readiness file, env variable, real user input or public selector.
// Fresh owned executable dir per trial. Publish marker without truncation or replacement.
// The original method, schema validation, and normal SDK transport are left intact.
fn fixture_park(implementation: Implementation, method: &str, batch: &AggregateBatch) -> Result<()> {
    use std::{fs::{self, OpenOptions}, io::Write, thread, time::Duration};
    ensure!(method == "calculation.aggregate", "marker must attest exact typed request");
    // The driver supplies a unique 0700 directory and verifies executable and child PID.
    let exe = std::env::current_exe()?;
    let dir = exe.parent().ok_or_else(|| anyhow::anyhow!("fixture executable has no parent"))?;
    let pid = std::process::id();
    let tmp = dir.join(format!(".provider-entered-{pid}.tmp"));
    let mut f = OpenOptions::new().write(true).create_new(true).open(&tmp)?;
    let tag = match implementation { Implementation::Fold => "fold", Implementation::Sorted => "sorted" };
    let record = json!({"pid":pid,"method":method,"implementation":tag,"count":batch.values.len(),"values":&batch.values});
    serde_json::to_writer(&mut f, &record)?;
    f.write_all(b"\\n")?;
    f.flush()?;
    drop(f);
    fs::hard_link(&tmp, dir.join("provider-entered"))?;
    fs::remove_file(tmp)?;
    thread::sleep(Duration::from_secs(12));
    anyhow::bail!("fixture fail-safe expired: host did not terminate parked invocation")
}
}
'''
dest.write_text(out)
