// External test only: child module of tool_terminal_binding_tests.rs.
use super::*;
use crate::core::{BoundTools, ToolExecutionBinding};
use std::{
    io::Write,
    mem::{size_of, size_of_val},
};

struct Tape {
    expected: ExecutionAttribution,
    session: SessionId,
    thread: ThreadId,
    turn: TurnId,
    fault: &'static str,
    policy: &'static str,
    cancel: CancellationToken,
    samples: Mutex<Vec<String>>,
    sequence: Mutex<u64>,
}

fn stable_result(result: &ToolResult) -> String {
    let mut r = result.clone();
    if let Some(o) = r.metadata.as_object_mut() {
        o.remove("duration_ms");
    }
    serde_json::to_string(&r).unwrap()
}
impl Tape {
    fn note(&self, key: &'static str, detail: impl std::fmt::Display) -> Result<()> {
        self.samples.lock().unwrap().push(format!("{key}:{detail}"));
        if self.fault == key {
            anyhow::bail!("fault at {key}")
        }
        Ok(())
    }
}
#[async_trait]
impl ToolExecutionRecorder for Tape {
    async fn tool_call_requested(
        &self,
        a: ExecutionAttribution,
        o: OperationOwner,
        c: &ToolCall,
    ) -> Result<()> {
        assert_eq!(a, self.expected);
        assert_eq!(o, OperationOwner::Workflow);
        self.note("record.request", serde_json::to_string(c)?)?;
        if self.fault == "cancel-request" {
            self.cancel.cancel();
        }
        Ok(())
    }
    async fn tool_approval_requested(
        &self,
        a: ExecutionAttribution,
        c: &ToolCall,
        reason: &str,
    ) -> Result<()> {
        assert_eq!(a, self.expected);
        assert_eq!(c.args["effective"], true);
        self.note("record.ask", reason)
    }
    async fn tool_call_resolved(
        &self,
        a: ExecutionAttribution,
        c: &ToolCall,
        outcome: &ToolCallResolution,
    ) -> Result<()> {
        assert_eq!(a, self.expected);
        self.note("record.resolved", format!("{}:{outcome:?}", c.args))
    }
    async fn tool_effect_recorded(
        &self,
        a: ExecutionAttribution,
        result: &ToolResult,
    ) -> Result<()> {
        assert_eq!(a, self.expected);
        self.note("record.effect", stable_result(result))
    }
    async fn tool_result_recorded(
        &self,
        a: ExecutionAttribution,
        result: &ToolResult,
    ) -> Result<()> {
        assert_eq!(a, self.expected);
        self.note("record.finish", stable_result(result))
    }
}

#[async_trait]
impl EventSink for Tape {
    async fn append(&self, mut e: EventEnvelope) -> Result<()> {
        assert_eq!(
            (e.session_id, e.thread_id, e.turn_id),
            (self.session, self.thread, Some(self.turn))
        );
        let mut seq = self.sequence.lock().unwrap();
        *seq += 1;
        assert_eq!(*seq, e.seq);
        let key = match &mut e.event {
            Event::ToolCallRequested {
                call,
                parent_call_id,
            } => {
                assert!(parent_call_id.is_none());
                assert_eq!(call.id, "call");
                "event.request"
            }
            Event::ToolCallResolved { call } => {
                assert_eq!(call.args["effective"], true);
                "event.resolved"
            }
            Event::ApprovalRequested { reason, .. } => {
                assert_eq!(reason, "fixture approval");
                "event.ask"
            }
            Event::ApprovalResolved { approved, .. } => {
                assert_eq!(*approved, self.policy == "approve");
                "event.approved"
            }
            Event::ToolTerminalBound { terminal, .. } => {
                assert_eq!(terminal.id, uuid::Uuid::nil());
                "event.terminal"
            }
            Event::ToolFinished { result } => {
                if let Some(o) = result.metadata.as_object_mut() {
                    o.remove("duration_ms");
                }
                "event.finish"
            }
            other => panic!("unexpected {other:?}"),
        };
        self.note(
            key,
            format!("{}:{}", e.seq, serde_json::to_string(&e.event)?),
        )
    }
}

#[async_trait]
impl ToolTerminalHost for Tape {
    async fn publish(
        &self,
        d: ToolTerminalDescriptor,
        _: Arc<dyn ToolTerminalController>,
    ) -> Result<ToolTerminalRef> {
        self.note("terminal.publish", &d.handle)?;
        Ok(ToolTerminalRef {
            id: uuid::Uuid::nil(),
            title: d.handle,
            tty: d.tty,
        })
    }
}

#[async_trait]
impl ExecutionHooks for Tape {
    async fn apply(&self, mut i: HookInput) -> Result<HookEvent> {
        assert_eq!(i.attribution, self.expected);
        match &mut i.event {
            HookEvent::BeforeTool { call, blocked, .. } => {
                self.note("hook.before", &call.args)?;
                call.args = json!({"effective":true});
                if self.fault == "blocked" {
                    *blocked = Some("blocked here".into());
                }
                if self.fault == "cancel-before" {
                    self.cancel.cancel();
                }
                if self.fault == "before-kind" {
                    return Ok(HookEvent::AfterTool {
                        call: call.clone(),
                        result: ToolResult::error("call".into(), "bad kind"),
                    });
                }
            }
            HookEvent::AfterTool { call, result } => {
                self.note("hook.after", stable_result(result))?;
                if self.fault == "after-kind" {
                    return Ok(HookEvent::BeforeTool {
                        call: call.clone(),
                        spec: None,
                        blocked: None,
                    });
                }
                result.output.push_str("|after");
            }
            other => panic!("unexpected hook {other:?}"),
        }
        Ok(i.event)
    }
}

impl ApprovalPolicy for Tape {
    fn evaluate(&self, c: &ToolCall, _: &PolicyContext) -> PolicyDecision {
        assert_eq!(c.args["effective"], true);
        self.note("policy", self.policy).unwrap();
        match self.policy {
            "allow" => PolicyDecision::Allow,
            "deny" => PolicyDecision::Deny {
                reason: "refused by policy".into(),
            },
            _ => PolicyDecision::Ask {
                reason: "fixture approval".into(),
            },
        }
    }
    fn evaluate_visibility(&self, _: &PolicyVisibilityContext) -> PolicyDecision {
        PolicyDecision::Allow
    }
}

#[async_trait]
impl ApprovalTransport for Tape {
    fn can_request_approval(&self) -> bool {
        true
    }
    async fn request_approval(&self, r: ApprovalRequest) -> Result<ApprovalResponse> {
        assert_eq!(
            r.origin.as_ref().unwrap().execution_id,
            self.expected.execution_id
        );
        self.note("transport", &r.reason)?;
        Ok(if self.policy == "approve" {
            ApprovalResponse::approve()
        } else {
            ApprovalResponse::deny("not approved")
        })
    }
}

#[tokio::test]
async fn arch27_presentation_lifecycle() -> Result<()> {
    let mut out = std::fs::File::create(std::env::var("ARCH27_TRACE")?)?;
    let mut sizes = std::fs::File::create(std::env::var("ARCH27_SIZES")?)?;
    writeln!(
        sizes,
        "ToolExecutionBinding {}",
        size_of::<ToolExecutionBinding>()
    )?;
    writeln!(sizes, "BoundTools {}", size_of::<BoundTools>())?;
    writeln!(
        sizes,
        "ModelExecutionBinding {}",
        size_of::<ModelExecutionBinding>()
    )?;
    for lane in ["agent+terminal", "agent", "detached"] {
        let attached = lane != "detached";
        let with_terminal = lane == "agent+terminal";
        for policy in ["approve", "reject", "allow", "deny"] {
            for fault in [
                "ok",
                "record.request",
                "record.ask",
                "record.resolved",
                "record.effect",
                "record.finish",
                "event.request",
                "event.resolved",
                "event.ask",
                "event.approved",
                "event.finish",
                "event.terminal",
                "terminal.publish",
                "hook.before",
                "hook.after",
                "transport",
                "blocked",
                "before-kind",
                "after-kind",
                "cancel-before",
                "cancel-request",
                "precanceled",
                "invalid",
                "missing",
            ] {
                if (!attached && fault.starts_with("event."))
                    || (!with_terminal
                        && (fault == "terminal.publish" || fault == "event.terminal"))
                    || (matches!(policy, "allow" | "deny")
                        && matches!(
                            fault,
                            "transport" | "event.ask" | "event.approved" | "record.ask"
                        ))
                    || (matches!(policy, "reject" | "deny")
                        && matches!(
                            fault,
                            "event.resolved" | "terminal.publish" | "event.terminal"
                        ))
                {
                    continue;
                }
                let registry = registry(false, false);
                let cancel = CancellationToken::new();
                let mut ctx = context(
                    &registry,
                    Arc::new(Facts::default()),
                    None,
                    Arc::new(InMemoryEventStore::new()),
                    cancel.clone(),
                );
                let id = ctx.execution.scope.execution_id;
                let t = Arc::new(Tape {
                    expected: if attached {
                        ExecutionAttribution::for_turn(
                            id,
                            ctx.session_id,
                            ctx.thread_id,
                            ctx.turn_id,
                        )
                    } else {
                        ExecutionAttribution::detached(id)
                    },
                    session: ctx.session_id,
                    thread: ctx.thread_id,
                    turn: ctx.turn_id,
                    policy,
                    fault,
                    cancel: cancel.clone(),
                    samples: Default::default(),
                    sequence: Default::default(),
                });
                ctx.events = Arc::new(EventEmitter::new(t.clone()));
                ctx.tool_recorder = t.clone();
                ctx.terminal_registry =
                    with_terminal.then(|| t.clone() as Arc<dyn ToolTerminalHost>);
                ctx.execution.policy = t.clone();
                ctx.execution.approval = t.clone();
                ctx.execution.hooks = t.clone();
                let task = AgentTask::new("test", registry.cwd.clone());
                let call = ToolCall::new(
                    "call",
                    if fault == "missing" {
                        "unknown"
                    } else {
                        "leaf"
                    },
                    if fault == "invalid" {
                        json!({"effective":"invalid"})
                    } else {
                        json!({})
                    },
                );
                if fault == "precanceled" {
                    cancel.cancel();
                }
                let result = if attached {
                    let operation = execute_agent_tool(&ctx, &task, call);
                    if fault == "ok" && policy == "approve" {
                        writeln!(sizes, "{lane} {}", size_of_val(&operation))?;
                    }
                    operation.await
                } else {
                    let bound = BoundTools::new(
                        registry.tools.clone(),
                        t.clone(),
                        t.clone(),
                        Arc::default(),
                        ToolExecutionBinding::detached(ctx.execution.scope.clone())
                            .with_recorder(t.clone()),
                    )
                    .with_hooks(t.clone());
                    let operation = bound.execute(task.cwd.clone(), call);
                    if fault == "ok" && policy == "approve" {
                        writeln!(sizes, "{lane} {}", size_of_val(&operation))?;
                    }
                    operation.await
                };
                let end = match result {
                    Ok(r) => stable_result(&r),
                    Err(e) => format!("ERR:{e:#}"),
                };
                let trace = t.samples.lock().unwrap();
                let keys: Vec<_> = trace.iter().map(|s| s.split_once(':').unwrap().0).collect();
                if fault == "ok" && policy == "approve" {
                    let mut expected = vec![
                        "record.request",
                        "event.request",
                        "hook.before",
                        "policy",
                        "record.ask",
                        "event.ask",
                        "transport",
                        "event.approved",
                        "record.resolved",
                        "event.resolved",
                        "terminal.publish",
                        "event.terminal",
                        "record.effect",
                        "hook.after",
                        "record.finish",
                        "event.finish",
                    ];
                    expected.retain(|s| {
                        (attached || !s.starts_with("event."))
                            && (with_terminal
                                || !matches!(*s, "terminal.publish" | "event.terminal"))
                    });
                    assert_eq!(keys, expected, "{lane} {policy} {fault}: {end}");
                }
                if !attached {
                    assert!(!keys.iter().any(|s| s.starts_with("event.")));
                }
                if fault == "terminal.publish" {
                    assert!(!keys.contains(&"event.terminal"));
                }
                if fault.starts_with("event.")
                    || fault.starts_with("record.")
                    || fault.starts_with("hook.")
                    || fault == "terminal.publish"
                    || fault == "transport"
                {
                    assert!(
                        keys.contains(&fault),
                        "missed injected failure: {lane} {policy} {fault}"
                    );
                    assert!(
                        end.contains(&format!("fault at {fault}")),
                        "{lane} {policy} {fault}: {end}"
                    );
                }
                writeln!(
                    out,
                    "{}",
                    serde_json::to_string(&(lane, policy, fault, &*trace, end))?
                )?;
            }
        }
    }
    Ok(())
}
