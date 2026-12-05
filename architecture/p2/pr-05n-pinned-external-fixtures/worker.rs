//! Fixed SDK transport shared by the two synthetic aggregate/v1 programs.
use anyhow::{Result, ensure};
use proteus_contracts::{
    aggregate_lab::{
        AUTHORITY, AggregateBatch, CONTRACT_VERSION, FEATURE, METHOD, MODULE_ID, SLOT,
    },
    contracts::{ProcessComponentExportInitialize, ProcessComponentExportManifest},
    record_store::AggregateResult,
};
use proteus_module_sdk::{Export, hosts::HostBridge};
use serde_json::Value;

pub(crate) fn run(aggregate: fn(Vec<i32>) -> AggregateResult) -> Result<()> {
    proteus_module_sdk::run_local_aggregate(move |export: ProcessComponentExportInitialize| {
        ensure!(
            export
                .module_config
                .as_object()
                .is_some_and(|config| config.is_empty()),
            "aggregate worker accepts no configuration"
        );
        Ok(Box::new(AggregateExport(aggregate)))
    })
}

struct AggregateExport(fn(Vec<i32>) -> AggregateResult);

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
        let batch: AggregateBatch = serde_json::from_value(params)?;
        batch.validate()?;
        Ok(serde_json::to_value((self.0)(batch.values))?)
    }
}
