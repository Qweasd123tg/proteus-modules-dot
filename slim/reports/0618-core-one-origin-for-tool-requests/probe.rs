mod arch137_request_origin {
    use super::*;
    use crate::core::{BoundTools, ToolExecutionBinding};
    use uuid::Uuid;

    #[derive(Default)]
    struct Trace(Mutex<Vec<(String, RequestOrigin)>>);
    #[async_trait]
    impl ApprovalTransport for Trace {
        fn can_request_approval(&self) -> bool {
            true
        }
        async fn request_approval(&self, r: ApprovalRequest) -> Result<ApprovalResponse> {
            let deny = r.call.id == "reject";
            self.0.lock().unwrap().push((r.call.id, r.origin.unwrap()));
            tokio::task::yield_now().await;
            Ok(if deny {
                ApprovalResponse::deny("denied on purpose")
            } else {
                ApprovalResponse::approve()
            })
        }
    }
    #[async_trait]
    impl UserInputTransport for Trace {
        fn can_request_user_input(&self) -> bool {
            true
        }
        async fn request_user_input(&self, r: UserInputRequest) -> Result<UserInputResponse> {
            self.0
                .lock()
                .unwrap()
                .push((r.request_id, r.origin.unwrap()));
            Ok(UserInputResponse::empty())
        }
    }
    struct Ask;
    impl ApprovalPolicy for Ask {
        fn evaluate(&self, _: &ToolCall, _: &PolicyContext) -> PolicyDecision {
            PolicyDecision::Ask {
                reason: "approval".into(),
            }
        }
        fn evaluate_visibility(&self, _: &PolicyVisibilityContext) -> PolicyDecision {
            PolicyDecision::Allow
        }
    }
    struct Question;
    fn preset() -> RequestOrigin {
        RequestOrigin::for_execution(ExecutionId::from_uuid(Uuid::from_u128(9000)))
            .with_label("preset")
    }
    #[async_trait]
    impl Tool for Question {
        fn spec(&self) -> ToolSpec {
            ToolSpec::new(
                "question",
                "input",
                json!({"type":"object"}),
                ToolSafety::ReadOnly,
            )
        }
        async fn invoke(&self, call: &ToolCall, context: ToolContext) -> Result<ToolResult> {
            assert_eq!(call.id, "ask");
            let input = context.user_input.unwrap();
            input
                .request_user_input(UserInputRequest::new("plain", context.cwd.clone(), vec![]))
                .await?;
            input
                .request_user_input(
                    UserInputRequest::new("preset", context.cwd, vec![]).with_origin(preset()),
                )
                .await?;
            Ok(ToolResult::ok(call.id.clone(), "ok"))
        }
    }
    async fn one(n: u128) -> Vec<(String, RequestOrigin)> {
        let mut reg = registry(false, false);
        reg.tools.register(Question).unwrap();
        reg.policy = Arc::new(Ask);
        let transport = Arc::new(Trace::default());
        let facts = Arc::new(Facts::default());
        let events = Arc::new(EventEmitter::new(Arc::new(InMemoryEventStore::new())));
        let (session, thread, turn) = (
            Uuid::from_u128(100 + n),
            Uuid::from_u128(200 + n),
            Uuid::from_u128(300 + n),
        );
        let eid = ExecutionId::from_uuid(Uuid::from_u128(400 + n));
        let scope = ExecutionScope::new(eid, CancellationToken::new());
        let binding = ModelExecutionBinding::for_turn(
            scope,
            events.clone(),
            session,
            thread,
            turn,
            Arc::new(NoopExecutionRecorder),
        )
        .with_tool_recorder(facts.clone());
        let context = reg.bind_context(&binding);
        let execution = reg
            .execution_context(binding, transport.clone(), PermissionMode::Normal)
            .unwrap();
        let mut ctx = reg
            .agent_workflow_context(
                execution,
                context,
                session,
                thread,
                turn,
                None,
                Default::default(),
                events,
                transport.clone(),
                None,
            )
            .with_tool_recorder(facts.clone());
        ctx.thread_label = match n % 4 {
            0 => None,
            1 => Some("".into()),
            2 => Some(format!("роль/{}💬", n)),
            _ => Some("λ".repeat(128)),
        };
        let task = AgentTask::new("check", reg.cwd.clone());
        let call = |id: &str, name: &str| ToolCall::new(id, name, json!({}));
        assert!(
            execute_agent_tool(&ctx, &task, call("ask", "question"))
                .await
                .unwrap()
                .ok
        );
        let denial = execute_agent_tool(&ctx, &task, call("reject", "question"))
            .await
            .unwrap();
        assert!(!denial.ok && denial.text_or_status().contains("denied on purpose"));
        assert!(
            execute_agent_tool(&ctx, &task, call("outer", "parent"))
                .await
                .unwrap()
                .ok
        );
        assert!(
            ctx.execution
                .operations
                .as_ref()
                .unwrap()
                .execute_tool(call("callback", "leaf"))
                .await
                .unwrap()
                .ok
        );
        let attr = ExecutionAttribution::for_turn(eid, session, thread, turn);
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
                attribution: attr,
                cwd: reg.cwd.clone(),
                conversation: None,
            })
            .await
            .unwrap();
        {
            let seen = facts.calls.lock().unwrap();
            assert_eq!(seen.len(), 6);
            assert!(seen.iter().all(|(_, attribution, _)| *attribution == attr));
        }
        let did = ExecutionId::from_uuid(Uuid::from_u128(500 + n));
        let scope = ExecutionScope::new(did, CancellationToken::new());
        let detached = reg
            .execution_context(
                ModelExecutionBinding::detached(scope.clone()),
                transport.clone(),
                PermissionMode::Normal,
            )
            .unwrap();
        assert!(
            detached
                .operations
                .as_ref()
                .unwrap()
                .execute_tool(call("detached-registry", "leaf"))
                .await
                .unwrap()
                .ok
        );
        let tools = BoundTools::from_execution(&detached, ToolExecutionBinding::detached(scope));
        assert!(
            tools
                .execute(reg.cwd.clone(), call("detached-tools", "leaf"))
                .await
                .unwrap()
                .ok
        );
        let base = RequestOrigin::for_turn(eid, thread, turn);
        let mut tagged = base.clone();
        tagged.label = ctx.thread_label.clone();
        let detached = RequestOrigin::for_execution(did);
        let trace = transport.0.lock().unwrap().clone();
        assert_eq!(
            trace,
            vec![
                ("ask".into(), tagged.clone()),
                ("plain".into(), tagged.clone()),
                ("preset".into(), preset()),
                ("reject".into(), tagged.clone()),
                ("outer".into(), tagged.clone()),
                ("nested-child".into(), tagged),
                ("callback".into(), base.clone()),
                ("hook-child".into(), base),
                ("detached-registry".into(), detached.clone()),
                ("detached-tools".into(), detached)
            ]
        );
        trace
    }
    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn protocol() {
        let handles = (0..48u128)
            .map(|n| tokio::spawn(one(n)))
            .collect::<Vec<_>>();
        for (n, handle) in handles.into_iter().enumerate() {
            for (id, origin) in handle.await.unwrap() {
                println!("OUT|{n}|{id}|{}", serde_json::to_string(&origin).unwrap());
            }
        }
        println!(
            "SIZE|{}|{}",
            std::mem::size_of::<ToolExecutionBinding>(),
            std::mem::size_of::<BoundTools>()
        );
    }
}
