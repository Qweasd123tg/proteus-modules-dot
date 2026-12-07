use anyhow::{Result, bail, ensure};
use proteus_module_sdk::{
    Export,
    contracts::{
        contracts::*,
        domain::{ConfigField, ConfigValueSchema, ModuleConfigSchema},
        model_standard::ModelCapabilities,
    },
    hosts::HostBridge,
};
use serde_json::{Value, json};
use std::{fs::OpenOptions, io::Write, path::PathBuf};

struct CatalogWorker {
    advertises: bool,
    mode: String,
    trace: PathBuf,
}
fn log(path: &std::path::Path, line: &str) -> Result<()> {
    writeln!(
        OpenOptions::new().create(true).append(true).open(path)?,
        "{line}"
    )?;
    Ok(())
}
impl Export for CatalogWorker {
    fn manifest(&self) -> ProcessComponentExportManifest {
        ProcessComponentExportManifest {
            slot: "model".into(),
            module_id: "demo".into(),
            contract_version: if self.mode == "bad-manifest" {
                "v0"
            } else {
                PROCESS_MODEL_CONTRACT_VERSION
            }
            .into(),
            composition: ProcessModuleComposition::SelectOne,
            module_features: if self.advertises {
                vec![MODEL_CATALOG_FEATURE.into()]
            } else {
                vec![]
            },
            config_schema: Some(ModuleConfigSchema {
                fields: vec![
                    ConfigField::new(
                        "mode",
                        "Catalog mode",
                        "Synthetic local fixture.",
                        ConfigValueSchema::choices(&[
                            ("catalog", "With catalog"),
                            ("absent", "Not negotiated"),
                            ("null", "Negotiated, empty"),
                            ("bad-manifest", "Invalid fixture manifest"),
                        ]),
                    )
                    .required(),
                ],
            }),
        }
    }
    fn invoke(&self, method: &str, params: Value, _: &HostBridge) -> Result<Value> {
        log(&self.trace, method)?;
        match method {
            PROCESS_MODEL_DESCRIBE_METHOD => {
                let req: ProcessModelDescribeRequest = serde_json::from_value(params)?;
                let n = match req.model.model.as_str() {
                    "first" => 128,
                    "second" => 512,
                    _ => bail!("unknown fixture model"),
                };
                Ok(serde_json::to_value(ProcessModelDescriptor {
                    adapter_id: "rust-fixture".into(),
                    capabilities: ModelCapabilities::empty().with_max_input_tokens(Some(n)),
                    hosted_tools: vec![],
                })?)
            }
            PROCESS_MODEL_CATALOG_METHOD => {
                ensure!(
                    self.advertises && params.is_null(),
                    "expected negotiated catalog with null argument"
                );
                if self.mode == "null" {
                    return Ok(Value::Null);
                }
                let catalog = ModelCatalog {
                    models: ["first", "second"]
                        .into_iter()
                        .map(|n| ModelCatalogEntry {
                            id: n.into(),
                            display_name: n.into(),
                            description: None,
                            hidden: n == "second",
                            reasoning_efforts: vec!["low".into()],
                            default_reasoning_effort: Some("low".into()),
                        })
                        .collect(),
                };
                catalog.validate().map_err(anyhow::Error::msg)?;
                Ok(serde_json::to_value(catalog)?)
            }
            other => bail!("unexpected model invocation: {other}"),
        }
    }
}
fn main() -> Result<()> {
    // The marker is supplied only by the local test. No model service, secrets or network.
    let trace = PathBuf::from(
        std::env::args()
            .nth(1)
            .ok_or_else(|| anyhow::anyhow!("expected a test trace path"))?,
    );
    log(&trace, "process-started")?;
    proteus_module_sdk::run(move |b| {
        log(&trace, "factory")?;
        ensure!(
            b.slot == "model"
                && b.module_id == "demo"
                && b.contract_version == PROCESS_MODEL_CONTRACT_VERSION
                && b.composition == ProcessModuleComposition::SelectOne,
            "unrecognized export"
        );
        let mode = b
            .module_config
            .get("mode")
            .and_then(Value::as_str)
            .ok_or_else(|| anyhow::anyhow!("missing mode"))?
            .to_owned();
        ensure!(
            b.module_config == json!({"mode":mode})
                && ["catalog", "absent", "null", "bad-manifest"].contains(&mode.as_str()),
            "unexpected fixture config"
        );
        let advertises =
            mode != "absent" && b.host_features.iter().any(|f| f == MODEL_CATALOG_FEATURE);
        Ok(Box::new(CatalogWorker {
            mode,
            advertises,
            trace: trace.clone(),
        }))
    })
}
