// NON-SHIPPABLE 05i domain-refusal fixture. NEVER install/run against user data.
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

#[derive(Clone, Copy, ValueEnum)]
pub(super) enum Implementation {
    Fold,
    Sorted,
}

impl Implementation {
    const fn child_argument(self) -> &'static str {
        match self {
            Self::Fold => "--internal-aggregate-fold",
            Self::Sorted => "--internal-aggregate-sorted",
        }
    }

    pub(super) fn from_child_argument(value: &std::ffi::OsStr) -> Option<Self> {
        [Self::Fold, Self::Sorted]
            .into_iter()
            .find(|implementation| value == implementation.child_argument())
    }
}

struct AggregateExport(Implementation);

pub(super) fn serve(implementation: Implementation) -> Result<()> {
    proteus_module_sdk::run_local_aggregate(move |export: ProcessComponentExportInitialize| {
        ensure!(
            export
                .module_config
                .as_object()
                .is_some_and(|config| config.is_empty()),
            "aggregate worker accepts no configuration"
        );
        Ok(Box::new(AggregateExport(implementation)))
    })
}

impl Export for AggregateExport {
    fn manifest(&self) -> ProcessComponentExportManifest {
        ProcessComponentExportManifest {
            slot: SLOT.into(),
            module_id: MODULE_ID.into(),
            contract_version: CONTRACT_VERSION.into(),
            composition: AUTHORITY.composition,
            module_features: vec![FEATURE.into()],
            config_schema: None,
        }
    }

    fn invoke(&self, method: &str, params: Value, _host: &HostBridge) -> Result<Value> {
        ensure!(method == METHOD, "unsupported aggregate method");
        let mut batch: AggregateBatch = serde_json::from_value(params)?;
        batch.validate()?;
        if matches!(self.0, Implementation::Fold) && batch.values.as_slice() == [5, -4, 10, 0] {
            fixture_refuse(method, &batch)?;
        }
        let count = batch.values.len() as u32;
        let (sum, min, max) = match self.0 {
            Implementation::Fold => batch
                .values
                .iter()
                .fold((0_i64, i32::MAX, i32::MIN), |(sum, min, max), &value| {
                    (sum + i64::from(value), min.min(value), max.max(value))
                }),
            Implementation::Sorted => {
                batch.values.sort_unstable();
                let sum = batch
                    .values
                    .chunk_by(|left, right| left == right)
                    .map(|group| i64::from(group[0]) * group.len() as i64)
                    .sum();
                (sum, batch.values[0], batch.values[batch.values.len() - 1])
            }
        };
        Ok(serde_json::to_value(AggregateResult {
            count,
            sum,
            min,
            max,
        })?)
    }
}


// No global writable readiness file, env variable, real user input or public selector.
// Fresh owned executable dir per trial. Publish marker without truncation or replacement.
// The original method, schema validation, and normal SDK transport are left intact.
fn fixture_refuse(method: &str, batch: &AggregateBatch) -> Result<()> {
    use std::{fs::{self, OpenOptions}, io::Write};
    ensure!(method == "calculation.aggregate", "marker must attest exact typed request");
    // The driver supplies a unique 0700 directory and verifies executable and child PID.
    let exe = std::env::current_exe()?;
    let dir = exe.parent().ok_or_else(|| anyhow::anyhow!("fixture executable has no parent"))?;
    let pid = std::process::id();
    let tmp = dir.join(format!(".provider-entered-{pid}.tmp"));
    let mut f = OpenOptions::new().write(true).create_new(true).open(&tmp)?;
    let record = json!({"pid":pid,"method":method,"implementation":"fold","count":batch.values.len(),"values":&batch.values});
    serde_json::to_writer(&mut f, &record)?;
    f.write_all(b"\n")?;
    f.flush()?;
    drop(f);
    fs::hard_link(&tmp, dir.join("provider-entered"))?;
    fs::remove_file(tmp)?;
    // Private deterministic barrier. A missing controller must not look like the tested refusal.
    let release = dir.join("provider-release");
    let until = std::time::Instant::now() + std::time::Duration::from_secs(1);
    loop {
        if release.try_exists()? { break; }
        ensure!(std::time::Instant::now() < until, "fixture controller did not release provider");
        std::thread::sleep(std::time::Duration::from_millis(2));
    }
    anyhow::bail!("PROTEUS_FIXTURE_DOMAIN_REFUSAL_05I: fold rejected canonical batch")
}
}
