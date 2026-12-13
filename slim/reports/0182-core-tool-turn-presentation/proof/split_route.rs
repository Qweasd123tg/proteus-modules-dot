//! Out-of-tree child of tool_terminal_binding_tests.rs. No production changes.
use super::*;

#[tokio::test]
async fn current_agent_and_captured_hook_keep_independent_routes() -> Result<()> {
    for (a, b) in [(true, true), (true, false), (false, true), (false, false)] {
        let registry = registry(false, false);
        let sa = Arc::new(InMemoryEventStore::new());
        let sb = Arc::new(InMemoryEventStore::new());
        let fa = Arc::new(Facts::default());
        let fb = Arc::new(Facts::default());
        let ta = Arc::new(Terminals::default());
        let tb = Arc::new(Terminals::default());
        let mut ctx = context(
            &registry,
            fa.clone(),
            a.then(|| ta.clone()),
            sa.clone(),
            CancellationToken::new(),
        );

        // A remains bound to the execution. B is the current invocation.
        ctx.events = Arc::new(EventEmitter::new(sb.clone()));
        ctx.tool_recorder = fb.clone();
        ctx.terminal_registry = b.then(|| tb.clone() as Arc<dyn ToolTerminalHost>);
        let task = AgentTask::new("fixture", registry.cwd.clone());
        let attribution = ExecutionAttribution::for_turn(
            ctx.execution.scope.execution_id,
            ctx.session_id,
            ctx.thread_id,
            ctx.turn_id,
        );
        for (id, name) in [("direct", "leaf"), ("outer", "parent")] {
            let result =
                execute_agent_tool(&ctx, &task, ToolCall::new(id, name, json!({}))).await?;
            assert!(result.ok);
            assert_eq!(
                result.metadata.get("tool_terminal").is_some(),
                b && id == "direct"
            );
        }
        assert!(sa.events().await.is_empty());
        assert!(fa.calls.lock().unwrap().is_empty());
        ctx.execution
            .hooks
            .apply(HookInput {
                event: HookEvent::BeforeStop {
                    task,
                    history: vec![],
                    output: AgentOutput::text("done"),
                    attempt: 0,
                    continuation: None,
                },
                attribution,
                cwd: registry.cwd.clone(),
                conversation: None,
            })
            .await?;

        for (sink, facts, terminals, enabled, is_hook) in
            [(&sa, &fa, &ta, a, true), (&sb, &fb, &tb, b, false)]
        {
            let events = sink.envelopes().await;
            let calls = facts.calls.lock().unwrap();
            let results = facts.results.lock().unwrap();
            let published = terminals.0.lock().unwrap();
            let mut expected = if is_hook {
                vec!["Rhook-child", "Ehook-child", "Thook-child", "Fhook-child"]
            } else {
                vec![
                    "Rdirect",
                    "Edirect",
                    "Tdirect",
                    "Fdirect",
                    "Router",
                    "Eouter",
                    "Rnested-child",
                    "Enested-child",
                    "Tnested-child",
                    "Fnested-child",
                    "Fouter",
                ]
            };
            expected.retain(|step| enabled || !step.starts_with('T'));
            let mut observed = Vec::new();
            for e in events {
                assert_eq!(
                    (e.session_id, e.thread_id, e.turn_id),
                    (ctx.session_id, ctx.thread_id, Some(ctx.turn_id))
                );
                match e.event {
                    Event::ToolCallRequested {
                        call,
                        parent_call_id,
                    } => {
                        assert_eq!(
                            parent_call_id.as_deref(),
                            (call.id == "nested-child").then_some("outer")
                        );
                        assert!(calls.iter().any(|(c, attr, owner)| c.id == call.id
                            && *attr == attribution
                            && match owner {
                                OperationOwner::Workflow =>
                                    matches!(c.id.as_str(), "direct" | "outer"),
                                OperationOwner::Tool { call_id } =>
                                    c.id == "nested-child" && call_id == "outer",
                                OperationOwner::Hook { .. } => c.id == "hook-child",
                            }));
                        observed.push(format!("R{}", call.id));
                    }
                    Event::ToolCallResolved { call } => {
                        if call.name == "leaf" {
                            assert_eq!(call.args["effective"], true);
                        }
                        observed.push(format!("E{}", call.id));
                    }
                    Event::ToolTerminalBound { call_id, terminal } => {
                        assert_eq!(terminal.title, call_id);
                        assert!(published.iter().any(|r| r.id == terminal.id));
                        let recorded = results.iter().find(|r| r.call_id == call_id).unwrap();
                        assert_eq!(
                            recorded.metadata["tool_terminal"],
                            serde_json::to_value(terminal)?
                        );
                        observed.push(format!("T{call_id}"));
                    }
                    Event::ToolFinished { result } => {
                        assert!(result.ok);
                        assert_eq!(
                            result.metadata.get("tool_terminal").is_some(),
                            enabled && result.call_id != "outer"
                        );
                        assert!(
                            results
                                .iter()
                                .any(|r| r.call_id == result.call_id
                                    && r.metadata == result.metadata)
                        );
                        observed.push(format!("F{}", result.call_id));
                    }
                    _ => continue,
                }
            }
            assert_eq!(
                observed, expected,
                "model registry={a} invocation registry={b} hook={is_hook}"
            );
            assert_eq!(calls.len(), if is_hook { 1 } else { 3 });
            assert_eq!(results.len(), calls.len());
            assert_eq!(
                published.len(),
                expected.iter().filter(|s| s.starts_with('T')).count()
            );
        }
    }
    Ok(())
}
