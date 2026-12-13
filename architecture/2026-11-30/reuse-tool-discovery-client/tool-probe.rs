
#[cfg(test)]
mod shared_tool_client_probe {
    use super::*;
    use crate::{
        contracts::ExecutionAttribution,
        domain::new_execution_id,
        process_adapters::{ProcessComponentConfig, ProcessComponentLauncher},
    };
    use proteus_module_protocol::ProcessExportBinding;
    use serde_json::json;

    #[tokio::test]
    async fn per_tool_timeout_and_explicit_override_remain_distinct() {
        let dir = tempfile::tempdir().unwrap();
        let ctor = |override_ms: Option<u64>| {
            let fixture = std::env::var("PROTEUS_TOOL_BUDGET_FIXTURE").unwrap();
            let examples = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../examples/modules");
            let launch = override_ms.map(|timeout_ms| json!({"timeout_ms":timeout_ms})).unwrap_or_else(|| json!({}));
            let config: ProcessComponentConfig = serde_json::from_value(json!({
                "command":"python3",
                "args":["-B", fixture, examples.to_str().unwrap()],
                "exports":{"tool":{"fixture":launch}}
            })).unwrap();
            let binding = ProcessExportBinding::new("tool", "fixture", PROCESS_TOOL_CONTRACT_VERSION, json!({})).unwrap();
            let export = ProcessComponentLauncher::new("budget-fixture", config, vec![binding]).unwrap()
                .export("tool", "fixture").unwrap();
            build_process_tools(&[export], dir.path(), &Default::default()).unwrap()
        };

        for limit in [None, Some(250)] {
            let tools = ctor(limit);
            assert_eq!(tools.len(), 2);
            for (name, timeout) in [("fixture_fast", 10), ("fixture_delayed", 20)] {
                let tool = &tools[name].tool;
                assert_eq!(tool.spec().timeout_ms, Some(timeout));
                let call = ToolCall::new("local-fixture", name, json!({}));
                let ctx = ToolContext::new(dir.path().to_path_buf(), ExecutionAttribution::detached(new_execution_id()));
                let result = tool.invoke(&call, ctx).await;
                if name == "fixture_delayed" && limit.is_some() {
                    let failure = format!("{:#}", result.unwrap_err());
                    assert!(failure.contains("timed out") || failure.contains("deadline"), "{failure}");
                } else {
                    let result = result.unwrap();
                    assert!(result.ok);
                    assert_eq!(result.output, name);
                }
            }
        }
    }
}
