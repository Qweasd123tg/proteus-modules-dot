
#[cfg(test)]
mod snapshot_probe {
    use super::*;
    use crate::{
        contracts::{CancellationToken, ExecutionAttribution, ExecutionScope},
        domain::AgentTask,
        process_adapters::{ProcessComponentConfig, ProcessComponentLauncher},
    };
    use proteus_module_protocol::ProcessExportBinding;
    use serde_json::json;

    struct Provider(&'static str);

    #[async_trait]
    impl RepoAwareContextProvider for Provider {
        async fn provide(
            &self,
            request: ProcessContextProviderInput,
            context: &ContextBuildInput,
        ) -> Result<Vec<ContextChunk>> {
            assert_eq!(request.task, context.task);
            assert_eq!(context.scope.execution_id, context.attribution.execution_id);
            assert!(!context.scope.cancellation.is_cancelled());
            Ok(vec![ContextChunk::new(
                self.0,
                &context.task.text,
            ).with_metadata(json!({"provider": request.provider_id, "text": context.task.text}))])
        }
    }

    #[tokio::test]
    async fn shipping_context_worker_preserves_lookup_order_and_per_build_input() {
        let command = std::env::var("PROTEUS_SNAPSHOT_CONTEXT_WORKER").unwrap();
        let work = tempfile::tempdir().unwrap();
        let slot = "context";
        let module = "simple";
        let config: ProcessComponentConfig = serde_json::from_value(json!({
            "command": command, "exports": {"context":{"simple":{}}}
        })).unwrap();
        let builder = |search| {
            let b = ProcessExportBinding::new(slot, module, PROCESS_CONTEXT_CONTRACT_VERSION,
                json!({"memory_provider":"memo", "search_provider":search, "max_search_results":3})
            ).unwrap();
            ProcessContextBuilder::new(
                ProcessComponentLauncher::new("context-snapshot-probe", config.clone(), vec![b])
                    .unwrap().export(slot, module).unwrap(),
                work.path(),
                vec![("memo".into(), Arc::new(Provider("first"))),
                     ("memo".into(), Arc::new(Provider("wrong"))),
                     ("search".into(), Arc::new(Provider("search")))],
            ).unwrap()
        };
        let input = |text: &str| {
            let scope = ExecutionScope::fresh(CancellationToken::new());
            let attribution = ExecutionAttribution::detached(scope.execution_id);
            ContextBuildInput::new(AgentTask::new(text, work.path().into()), scope, attribution)
        };
        let b = builder("search");
        let (a, z) = tokio::join!(b.build(input("alpha α")), b.build(input("zeta ζ")));
        for (bundle, label) in [(a.unwrap(), "alpha α"), (z.unwrap(), "zeta ζ")] {
            assert_eq!(bundle.chunks.iter().map(|c| c.source.as_str()).collect::<Vec<_>>(),
                       ["task", "first", "search"]);
            assert!(bundle.chunks.iter().all(|c| c.content == label));
        }
        let bad = builder("unknown").build(input("fallback")).await.unwrap();
        assert_eq!(bad.chunks[1].source, "first");
        assert!(bad.chunks[2].content.contains("unknown context provider: unknown"));
    }
}
