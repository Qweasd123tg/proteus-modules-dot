use anyhow::{Result, ensure};
use proteus_module_sdk::{
    Export,
    contracts::{
        contracts::{
            PROCESS_WORKFLOW_CONTRACT_VERSION, PROCESS_WORKFLOW_METHOD,
            ProcessComponentExportManifest, ProcessModuleComposition, ProcessWorkflowInput,
            ProcessWorkflowResponse, WorkflowOutput,
        },
        domain::AgentOutput,
        process_module::WorkflowModuleHost,
    },
    hosts::{HostBridge, WorkflowHostBridge},
};
use serde_json::{Value, json};

const MODULE_ID: &str = "context-inspect";

struct ContextInspect(ProcessComponentExportManifest);

impl Export for ContextInspect {
    fn manifest(&self) -> ProcessComponentExportManifest {
        self.0.clone()
    }

    fn invoke(&self, method: &str, params: Value, host: &HostBridge) -> Result<Value> {
        ensure!(method == PROCESS_WORKFLOW_METHOD, "expected workflow/run");
        let input: ProcessWorkflowInput = serde_json::from_value(params)?;
        ensure!(
            input.history.is_empty()
                && input.runtime.conversation.is_none()
                && input.runtime.model_ref.is_none(),
            "context-inspect expects a standalone invocation without a model"
        );

        // The SDK makes the real host.context.build callback on this invocation.
        let bundle = WorkflowHostBridge(host.clone()).build_context(&input.task)?;
        let chunks: Vec<_> = bundle
            .chunks
            .iter()
            .map(|chunk| json!({"source": chunk.source, "utf8_bytes": chunk.content.len()}))
            .collect();
        let output = AgentOutput::new(
            format!("{} context chunk(s)", chunks.len()),
            json!({
                "execution_id": input.runtime.execution_id,
                "chunks": chunks,
                "token_estimate": bundle.token_estimate,
            }),
        );
        Ok(serde_json::to_value(ProcessWorkflowResponse::new(
            WorkflowOutput::new(output, vec![]),
        ))?)
    }
}

fn main() -> Result<()> {
    proteus_module_sdk::run(|config| {
        ensure!(
            config.slot == "workflow"
                && config.module_id == MODULE_ID
                && config.contract_version == PROCESS_WORKFLOW_CONTRACT_VERSION
                && config.composition == ProcessModuleComposition::SelectOne
                && config
                    .module_config
                    .as_object()
                    .is_some_and(serde_json::Map::is_empty),
            "expected workflow/{MODULE_ID} with the current contract and empty config"
        );
        Ok(Box::new(ContextInspect(ProcessComponentExportManifest {
            slot: config.slot,
            module_id: config.module_id,
            contract_version: config.contract_version,
            composition: config.composition,
            module_features: vec![],
            config_schema: None,
        })))
    })
}
