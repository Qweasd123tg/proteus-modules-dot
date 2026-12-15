// ARCH136: append only to the scratch copy of nested_scheduling.rs.
struct FrameSpy {
    id: String,
    count: AtomicUsize,
}
#[async_trait]
impl ToolHost for FrameSpy {
    async fn complete_model(&self, req: CanonicalModelRequest) -> Result<CanonicalModelResponse> {
        use crate::core::model_call_scope::{
            current_operation_owner, current_tool_lineage, operation_cancellation,
        };
        self.count.fetch_add(1, Ordering::Relaxed);
        let fallback = CancellationToken::new();
        fallback.cancel();
        for _ in 0..2 {
            tokio::task::yield_now().await;
            assert_eq!(
                current_operation_owner(),
                OperationOwner::Tool {
                    call_id: self.id.clone()
                }
            );
            assert_eq!(current_tool_lineage().len(), 1);
            assert!(!operation_cancellation(&fallback).is_cancelled());
        }
        if req.model.model == "error" {
            anyhow::bail!("synthetic model refusal");
        }
        Ok(CanonicalModelResponse::new(
            CanonicalMessage::text(MessageRole::Assistant, self.id.clone()),
            vec![],
            FinishReason::Stop,
        ))
    }
    async fn execute_tool(&self, _: ToolCall) -> Result<ToolResult> {
        panic!("nested tools must go through BoundTools");
    }
}

#[tokio::test]
async fn arch136_host_capture() {
    use crate::core::model_call_scope::{current_operation_owner, current_tool_lineage};
    for bound in [false, true] {
        for i in 0..8 {
            let (captured, mut receiver) = mpsc::unbounded_channel();
            let release = Arc::new(Semaphore::new(0));
            let mut registry = ToolRegistry::new();
            registry
                .register_arc(
                    ToolSource::builtin("probe"),
                    Arc::new(CaptureParent {
                        captured,
                        release: release.clone(),
                    }),
                )
                .unwrap();
            let cancellation = CancellationToken::new();
            let id = format!("parent-{i}");
            let spy = Arc::new(FrameSpy {
                id: id.clone(),
                count: AtomicUsize::new(0),
            });
            let tools = BoundTools::new(
                registry,
                Arc::new(AskChild),
                Arc::new(Approval {
                    calls: AtomicUsize::new(0),
                    approved: true,
                }),
                Arc::default(),
                ToolExecutionBinding::detached(ExecutionScope::fresh(cancellation.clone())),
            )
            .with_operations(bound.then(|| spy.clone() as Arc<dyn ToolHost>));
            let id2 = id.clone();
            let task = tokio::spawn(async move {
                tools
                    .execute("/tmp".into(), ToolCall::new(id2, "parent", json!({})))
                    .await
            });
            let host = timeout(GUARD, receiver.recv()).await.unwrap().unwrap();
            let held = Arc::strong_count(&spy);
            let size = std::mem::size_of_val(host.as_ref());
            assert!(!host.is_cancelled());
            let mut calls = vec![];
            for n in 0..8 {
                let host = host.clone();
                calls.push(tokio::spawn(async move {
                    let mut req = request();
                    if n % 2 == 1 {
                        req.model.model = "error".into();
                    }
                    let out = host.complete_model(req).await;
                    assert_eq!(current_operation_owner(), OperationOwner::Workflow);
                    assert!(current_tool_lineage().is_empty());
                    match out {
                        Ok(response) => response.messages[0].display_text(),
                        Err(err) => err.to_string(),
                    }
                }));
            }
            for (n, task) in calls.into_iter().enumerate() {
                let msg = timeout(GUARD, task).await.unwrap().unwrap();
                let expected = if !bound {
                    "model callbacks are not bound"
                } else if n % 2 == 0 {
                    id.as_str()
                } else {
                    "synthetic model refusal"
                };
                assert_eq!(msg, expected);
                println!("OUT|{bound}|{i}|{n}|{msg}");
            }
            assert_eq!(spy.count.load(Ordering::Relaxed), if bound { 8 } else { 0 });
            assert!(
                host.execute_tool(call("parent"))
                    .await
                    .unwrap_err()
                    .to_string()
                    .contains("nested tool cycle")
            );
            release.add_permits(1);
            assert!(timeout(GUARD, task).await.unwrap().unwrap().unwrap().ok);
            let done = Arc::strong_count(&spy);
            cancellation.cancel();
            assert!(host.is_cancelled());
            assert!(
                host.execute_tool(call("parent"))
                    .await
                    .unwrap_err()
                    .to_string()
                    .contains("canceled before scheduling")
            );
            drop(host);
            let dropped = Arc::strong_count(&spy);
            assert_eq!(dropped, 1);
            println!("SIZE|{bound}|{i}|{size}|{held}|{done}|{dropped}");
        }
    }
}
