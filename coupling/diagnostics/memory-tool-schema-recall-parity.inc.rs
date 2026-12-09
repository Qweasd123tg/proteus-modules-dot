#[cfg(test)]
mod wave94_diagnostic {
    use super::*;
    use proteus_contracts::{
        contracts::{ExecutionAttribution, ProcessToolDefinition},
        domain::new_execution_id,
    };
    use std::sync::Mutex;

    #[derive(Default)]
    struct Store(Mutex<Vec<(String, usize)>>);

    impl crate::MemoryStore for Store {
        fn remember(&self, _: &MemoryItem) -> ProcessModuleResult<()> {
            panic!("the diagnostic must not perform writes")
        }

        fn recall(&self, query: &MemoryQuery) -> ProcessModuleResult<Vec<MemoryItem>> {
            self.0
                .lock()
                .unwrap()
                .push((query.text.clone(), query.limit));
            Ok(vec![])
        }
    }

    struct Host;

    impl ToolModuleHost for Host {
        fn is_cancelled(&self) -> ProcessModuleResult<bool> {
            Ok(false)
        }
    }

    #[test]
    fn process_schema_and_runtime_recall_keep_same_limit_contract() {
        let store = Arc::new(Store::default());
        let remember = MemoryTool {
            store: store.clone(),
            remember: true,
        };
        let recall = MemoryTool {
            store: store.clone(),
            remember: false,
        };
        let defs: Vec<_> = [&remember, &recall]
            .into_iter()
            .map(|tool| {
                let raw = tool.spec_json();
                (
                    raw.clone(),
                    ProcessToolDefinition {
                        spec: serde_json::from_str(&raw).unwrap(),
                        model_visible: tool.model_visible(),
                        user_command: tool.user_command(),
                    },
                )
            })
            .collect();
        let print_parity: Vec<_> = defs.iter().map(|(raw, def)| (raw, def)).collect();
        println!(
            "tool_definition_wire={}",
            serde_json::to_string(&print_parity).unwrap()
        );
        assert!(store.0.lock().unwrap().is_empty());
        assert_eq!(defs[0].1.spec.name, "remember_fact");
        assert_eq!(defs[0].1.spec.safety, ToolSafety::WritesFiles);
        assert_eq!(defs[1].1.spec.name, "recall_memory");
        assert_eq!(defs[1].1.spec.safety, ToolSafety::ReadOnly);
        assert_eq!(
            serde_json::from_str::<Value>(&defs[1].0).unwrap()["input_schema"]["properties"]["limit"]
                ["default"],
            20
        );

        let context = serde_json::to_string(&ToolModuleInvocationContext {
            cwd: ".".into(),
            attribution: ExecutionAttribution::detached(new_execution_id()),
            skills: Default::default(),
            config: Value::Null,
        })
        .unwrap();

        let mut results = Vec::new();
        for args in [
            json!({"query":"test"}),
            json!({"query":"test","limit":0}),
            json!({"query":"test","limit":3}),
        ] {
            let r = recall
                .invoke_json(
                    serde_json::to_string(&ToolCall::new("call_w94", "recall_memory", args))
                        .unwrap(),
                    context.clone(),
                    &mut Host,
                )
                .unwrap();
            assert!(serde_json::from_str::<ToolResult>(&r).unwrap().ok);
            results.push(r);
        }
        println!(
            "recall_result_wire={}",
            serde_json::to_string(&results).unwrap()
        );
        assert_eq!(
            *store.0.lock().unwrap(),
            [
                ("test".to_owned(), 20),
                ("test".to_owned(), 0),
                ("test".to_owned(), 3)
            ]
        );
    }
}
