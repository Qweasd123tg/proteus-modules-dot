use super::*;
use crate::contracts::{
    ConversationReader, ConversationSnapshot, HookHandler, HookHost, HookResponse, ToolRegistry,
};
use crate::core::{
    HeadlessApprovalTransport,
    registry::{RuntimeCfg, RuntimeRegistry},
};
use crate::domain::{ExecutionId, PermissionMode};
use std::sync::atomic::{AtomicUsize, Ordering};

struct FixtureReader(AtomicUsize);
#[async_trait]
impl ConversationReader for FixtureReader {
    async fn read(&self) -> Result<ConversationSnapshot> {
        self.0.fetch_add(1, Ordering::Relaxed);
        Ok(ConversationSnapshot {
            revision: 23,
            messages: vec![],
            model_context: vec![],
        })
    }
}
struct FixtureHook {
    inputs: std::sync::Mutex<Vec<serde_json::Value>>,
    reject: bool,
}
#[async_trait]
impl HookHandler for FixtureHook {
    async fn invoke(&self, input: HookInput, _: Arc<dyn HookHost>) -> Result<HookResponse> {
        let HookEvent::BeforeModel { origin, request } = input.event else {
            panic!("unexpected event")
        };
        self.inputs.lock().unwrap().push(serde_json::json!({
            "owner":input.attribution,
            "cwd":input.cwd,
            "rev":input.conversation.as_ref().map(|c|c.revision),
            "origin":origin,"op":request.operation,
            "ids":request.client_metadata
        }));
        if self.reject {
            anyhow::bail!("fixture hook declined");
        }
        Ok(HookResponse::Continue)
    }
}
#[tokio::test]
async fn attribution_from_registry_matches_request_and_bound_identity() {
    let mut n = 0u128;
    let mut counts = [0usize; 6];
    println!(
        "SIZES binding={} model={} attribution={}",
        std::mem::size_of::<ModelExecutionBinding>(),
        std::mem::size_of::<BoundModel>(),
        std::mem::size_of::<ExecutionAttribution>()
    );
    for shape in 0..4 {
        for aux in [false, true] {
            for op in [ModelOperation::Complete, ModelOperation::Compact] {
                for case in [
                    "ok",
                    "matching",
                    "reject",
                    "wrong-session",
                    "wrong-thread",
                    "wrong-turn",
                    "unsubscribed",
                    "cancel",
                ] {
                    n += 1;
                    let id = |i: u128| uuid::Uuid::from_u128(16 * n + i);
                    let exec = ExecutionId::from_uuid(id(1));
                    let (session, thread, turn) = (id(2), id(3), id(4));
                    let scope = ExecutionScope::new(exec, CancellationToken::new());
                    let reader = Arc::new(FixtureReader(AtomicUsize::new(0)));
                    let recorder = Arc::new(CollectingExecutionRecorder::default());
                    let mut binding = match shape {
                        0 => ModelExecutionBinding::detached(scope.clone()),
                        1 => ModelExecutionBinding::with_recorder(scope.clone(), recorder.clone()),
                        _ => ModelExecutionBinding::for_turn(
                            scope.clone(),
                            Arc::new(EventEmitter::new(Arc::new(CollectingSink::default()))),
                            session,
                            thread,
                            turn,
                            recorder.clone(),
                        ),
                    };
                    if shape == 3 {
                        binding = binding.with_conversation(reader.clone());
                    }
                    let expected = if shape < 2 {
                        ExecutionAttribution::detached(exec)
                    } else {
                        ExecutionAttribution::for_turn(exec, session, thread, turn)
                    };
                    assert_eq!(binding.attribution(), expected);
                    let hook = Arc::new(FixtureHook {
                        inputs: Default::default(),
                        reject: case == "reject",
                    });
                    let adapter = Arc::new(NativeAdapter {
                        supported: true,
                        ..Default::default()
                    });
                    let mut subscriptions = Default::default();
                    if case == "unsubscribed" {
                        subscriptions = serde_json::from_str(r#"{"observe":[]}"#).unwrap();
                    }
                    let reg = RuntimeRegistry {
                        hook_subscriptions: Arc::new(subscriptions),
                        hooks: vec![("observe".into(), hook.clone())],
                        model_service: Some(Arc::new(ModelService::new(adapter.clone()))),
                        cwd: "fixture/пример".into(),
                        runtime_config: RuntimeCfg {
                            model_timeout_ms: 0,
                        },
                        policy: Arc::new(crate::stubs::DenyAllPolicy),
                        tools: ToolRegistry::new(),
                        tool_allowlist: None,
                    };
                    let execution = reg
                        .execution_context_for_model(
                            binding,
                            Arc::new(HeadlessApprovalTransport),
                            PermissionMode::Plan,
                            None,
                        )
                        .unwrap();
                    let mut req = request("native-probe", "owner").with_operation(op);
                    let mut ids = BTreeMap::new();
                    if shape >= 2 {
                        for (k, v) in [
                            ("session_id", session),
                            ("thread_id", thread),
                            ("turn_id", turn),
                        ] {
                            ids.insert(k.to_owned(), v.to_string());
                        }
                    }
                    if case == "matching" {
                        req.client_metadata = ids.clone();
                    }
                    if let Some(k) = case.strip_prefix("wrong-") {
                        req.client_metadata
                            .insert(format!("{k}_id"), id(10).to_string());
                    }
                    if case == "cancel" {
                        scope.cancellation.cancel();
                    }
                    let result = if aux {
                        execution
                            .operations
                            .as_ref()
                            .unwrap()
                            .complete_model(req)
                            .await
                    } else {
                        execution.require_model().unwrap().complete(req).await
                    };
                    let error = result.err().map(|e| format!("{e:#}"));
                    let skip = aux && op == ModelOperation::Complete;
                    let conflict = case.starts_with("wrong-");
                    let called = !skip && !conflict && case != "unsubscribed" && case != "cancel";
                    let refused = called && case == "reject";
                    let success = !conflict && !refused && case != "cancel";
                    assert_eq!(error.is_none(), success, "{n} {case} {error:?}");
                    if refused {
                        assert_eq!(error.as_deref(), Some("fixture hook declined"));
                    }
                    if conflict {
                        assert!(error.as_ref().unwrap().contains(if shape < 2 {
                            "detached model execution"
                        } else {
                            "conflicts with bound value"
                        }));
                    }
                    let recorded = recorder.facts.lock().await;
                    let requests = adapter.requests.lock().unwrap();
                    let calls = hook.inputs.lock().unwrap();
                    assert_eq!(requests.len(), usize::from(success));
                    if success {
                        assert_eq!(requests[0].client_metadata, ids);
                    }
                    if shape == 0 {
                        assert!(recorded.requests.is_empty());
                    } else if success {
                        assert_eq!(recorded.requests[0].2.client_metadata, ids);
                    }
                    assert_eq!(calls.len(), usize::from(called), "{n} {case} {error:?}");
                    if called {
                        let expected_origin = if aux {
                            ModelCallOrigin::Auxiliary
                        } else {
                            ModelCallOrigin::Direct
                        };
                        assert_eq!(
                            calls[0],
                            serde_json::json!({
                                "owner":expected,"cwd":"fixture/пример","rev":(shape==3).then_some(23),
                                "origin":expected_origin,"op":op,"ids":ids
                            })
                        );
                    }
                    let reads = reader.0.load(Ordering::Relaxed);
                    assert_eq!(
                        reads,
                        usize::from(shape == 3 && !skip && !conflict && case != "unsubscribed")
                    );
                    counts[0] += usize::from(success);
                    counts[1] += calls.len();
                    counts[2] += reads;
                    counts[3] += usize::from(refused);
                    counts[4] += usize::from(conflict);
                    counts[5] += usize::from(case == "cancel");
                    println!(
                        "TRACE {}",
                        serde_json::json!({
                            "row":n,"shape":shape,"aux":aux,"op":op,"case":case,"calls":*calls,"reads":reads,
                            "adapter":requests.len(),"err":error,"recorded":[recorded.requests.len(),recorded.responses.len(),recorded.errors.len()]
                        })
                    );
                }
            }
        }
    }
    assert_eq!(n, 128);
    println!("OUTCOMES success/hooks/reads/reject/conflict/cancel={counts:?}");
}
