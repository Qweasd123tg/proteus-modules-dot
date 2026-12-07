//! Standalone synthetic author fixture. No model, filesystem access, or host callbacks.
use anyhow::{Result, bail, ensure};
use proteus_module_sdk::{
    Export,
    contracts::{
        contracts::{
            ProcessComponentExportInitialize, ProcessModuleComposition, ProcessToolDefinition,
            ProcessToolInvokeInput,
        },
        domain::{ToolSafety, ToolSpec},
        process_module::ToolModuleHost,
    },
    tool::{ToolExport, ToolModule},
};
use serde_json::{Value, json};

#[cfg(feature = "direct-content")]
use proteus_content_types::{ToolContent, ToolResult};
#[cfg(not(feature = "direct-content"))]
use proteus_module_sdk::contracts::domain::{ToolContent, ToolResult};

const MODULE: &str = "external-author-probe";
const TOOL: &str = "external_author_probe";

struct Probe;

impl ToolModule for Probe {
    fn definitions(&self) -> Vec<ProcessToolDefinition> {
        vec![ProcessToolDefinition {
            spec: ToolSpec::new(
                TOOL,
                "Synthetic v7 compatibility probe",
                json!({
                    "type": "object",
                    "required": ["case"],
                    "properties": {
                        "case": {
                            "type": "string",
                            "enum": [
                                "ok", "domain_error", "module_error",
                                "wrong_call_id", "disconnect"
                            ]
                        }
                    },
                    "additionalProperties": false
                }),
                ToolSafety::ReadOnly,
            ),
            model_visible: true,
            user_command: None,
        }]
    }

    fn invoke(
        &self,
        input: ProcessToolInvokeInput,
        _host: &mut dyn ToolModuleHost,
    ) -> Result<ToolResult> {
        let kind = input.call.args["case"].as_str().unwrap_or("");
        match kind {
            "ok" => Ok(ToolResult::ok(input.call.id, "")
                .with_content(vec![
                    ToolContent::Text { text: "строка\nβ".into() },
                    ToolContent::Json { value: json!({"rows": [1, null, true]}) },
                    ToolContent::Image {
                        mime_type: "image/png".into(),
                        data: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC".into(),
                    },
                    ToolContent::Binary {
                        mime_type: "application/octet-stream".into(),
                        data: "AAF//w==".into(),
                    },
                ])
                .with_metadata(json!({"fixture": {"kind": "external-author"}}))),
            "domain_error" => Ok(ToolResult::error(input.call.id, "synthetic domain refusal")),
            "module_error" => bail!("synthetic module invocation failed"),
            "wrong_call_id" => Ok(ToolResult::ok("deliberately-foreign-call-id".into(), "reject me")),
            // A genuine EOF rather than a JSON-RPC error; exits only this fixture
            // process and should be the final case in a fresh worker.
            "disconnect" => std::process::exit(86),
            _ => bail!("unexpected fixture input"),
        }
    }
}

fn factory(binding: ProcessComponentExportInitialize) -> Result<Box<dyn Export>> {
    ensure!(
        binding.module_id == MODULE
            && binding.composition == ProcessModuleComposition::OrderedMany
            && binding.module_config == Value::Object(Default::default()),
        "unsupported synthetic export binding"
    );
    // ToolExport validates the tool slot/version and the catalog.
    Ok(Box::new(ToolExport::new(binding, Probe)?))
}

fn main() -> Result<()> {
    proteus_module_sdk::run(factory)
}
