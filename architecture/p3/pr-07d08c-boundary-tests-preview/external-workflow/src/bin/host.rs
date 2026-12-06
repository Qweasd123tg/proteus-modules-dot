use std::{path::PathBuf, sync::Arc};

use anyhow::{Context, Result, ensure};
use proteus_core::core::{AppConfig, HeadlessApprovalTransport, PreparedAssembly};
use proteus_module_sdk::contracts::{
    contracts::{CancellationToken, ExecutionScope},
    domain::{AgentTask, PermissionMode},
};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<()> {
    let mut args = std::env::args_os().skip(1);
    let usage = "usage: context-inspect-host /absolute/profile.toml /temporary/workspace TEXT";
    let profile = PathBuf::from(args.next().context(usage)?);
    let workspace = PathBuf::from(args.next().context(usage)?).canonicalize()?;
    let text = args
        .next()
        .context(usage)?
        .into_string()
        .map_err(|_| anyhow::anyhow!("TEXT must be UTF-8"))?;
    ensure!(args.next().is_none() && profile.is_absolute(), "{usage}");
    ensure!(workspace.is_dir(), "expected a workspace directory");

    // A trusted embedder explicitly selects this profile and its executable paths.
    let config = AppConfig::load(Some(&profile)).await?;
    ensure!(
        config.selected_model_config()?.is_none() && config.modules.session_storage.is_none(),
        "the example profile must not configure a model or session storage"
    );
    let assembly = PreparedAssembly::from_config(config, workspace.clone(), Some(&profile))?;
    let registry = assembly.registry();
    let scope = ExecutionScope::fresh(CancellationToken::new());
    let expected_id = scope.execution_id.to_string();
    let context = registry.workflow_execution_context(
        scope,
        Arc::new(HeadlessApprovalTransport),
        PermissionMode::Normal,
    )?;
    ensure!(
        context.agent().is_err()
            && context.execution().model.is_none()
            && context.execution().tools.specs().is_empty(),
        "expected an invocation without chat, model or tools"
    );
    let result = registry
        .workflow
        .run(AgentTask::new(text, workspace), vec![], context)
        .await?;
    ensure!(
        result.new_messages.is_empty()
            && result.history_replacement.is_none()
            && result.compactions.is_empty()
            && result.output.metadata["execution_id"].as_str() == Some(expected_id.as_str()),
        "unexpected history or execution identity"
    );
    println!("{}", serde_json::to_string_pretty(&result.output.metadata)?);
    Ok(())
}
