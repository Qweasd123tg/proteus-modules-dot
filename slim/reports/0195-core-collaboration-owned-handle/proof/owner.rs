// Lab-only: a live child belongs to the host that created its current handle.
// No process, filesystem, network, clock-based coordination or product edits.
use super::super::control::IdleFollowup;
use super::*;
const THREAD: &str = "11111111-2222-4333-8444-555555555555";
const TARGET: &str = "/root/scan";

type Log = Arc<Mutex<Vec<String>>>;
struct Host {
    id: SessionId,
    label: &'static str,
    mode: &'static str,
    log: Log,
    spawn: CancellationToken,
    entered: CancellationToken,
    finish: CancellationToken,
}
impl Host {
    fn new(id: SessionId, label: &'static str, mode: &'static str, log: Log) -> Arc<Self> {
        let x = Arc::new(Self {
            id,
            label,
            mode,
            log,
            spawn: CancellationToken::new(),
            entered: CancellationToken::new(),
            finish: CancellationToken::new(),
        });
        if label == "A" {
            x.spawn.cancel();
        }
        x
    }
    fn ctx(self: &Arc<Self>) -> ToolContext {
        let mut ctx = context(Arc::new(TestHost::new(self.id)));
        ctx.agent_control = Some(self.clone());
        ctx
    }
    fn handle(&self) -> AgentControlHandle {
        AgentControlHandle::new(
            format!("child-{}", self.label),
            "explore",
            THREAD.parse().unwrap(),
        )
    }
    fn event(&self, h: &AgentControlHandle, op: &str) {
        assert_eq!(h.spawn_id, self.handle().spawn_id);
        assert_eq!(h.child_thread_id.to_string(), THREAD);
        assert_eq!(h.role, "explore");
        self.log
            .lock()
            .unwrap()
            .push(format!("{}:{}:{}", self.label, h.spawn_id, op));
    }
}
#[async_trait]
impl AgentControlToolHost for Host {
    fn session_id(&self) -> Option<SessionId> {
        Some(self.id)
    }
    async fn run_agent(&self, _: AgentControlRequest) -> Result<AgentControlResult> {
        unreachable!()
    }
    async fn spawn_agent(&self, r: AgentControlRequest) -> Result<AgentControlHandle> {
        assert_ne!(self.label, "C");
        assert_eq!(r.metadata["agent_control_target"], TARGET);
        assert_eq!(r.role, "explore");
        assert_eq!(r.description.as_deref(), Some("scan"));
        if self.label == "B" {
            assert_eq!(r.metadata["task_id"], THREAD);
        } else {
            assert!(r.metadata.get("task_id").is_none());
        }
        self.log
            .lock()
            .unwrap()
            .push(format!("{}:spawn", self.label));
        self.spawn.cancelled().await;
        if self.mode == "fail" {
            return Err(anyhow!("B: offline"));
        }
        Ok(self.handle())
    }
    async fn send_agent(&self, h: &AgentControlHandle, m: AgentControlMessage) -> Result<()> {
        assert_eq!(m.target.as_str(), TARGET);
        self.event(h, &format!("send:{}", m.content));
        if self.mode == "send_err" {
            return Err(anyhow!("B: mailbox busy"));
        }
        Ok(())
    }
    async fn cancel_agent(&self, h: &AgentControlHandle) -> Result<()> {
        self.event(h, "cancel");
        if self.mode == "cancel_err" {
            return Err(anyhow!("B: already stopping"));
        }
        Ok(())
    }
    async fn wait_agent(&self, h: &AgentControlHandle) -> Result<AgentControlResult> {
        self.event(h, "wait");
        self.entered.cancel();
        self.finish.cancelled().await;
        if self.mode == "wait_err" {
            return Err(anyhow!("B: no result"));
        }
        let state = if self.mode == "cancelled" {
            AgentLifecycleStatus::Cancelled
        } else {
            AgentLifecycleStatus::Completed
        };
        Ok(
            AgentControlResult::new(format!("done-{}", self.label), state)
                .with_child_thread_id(h.child_thread_id)
                .with_metadata(json!({"resumable":true})),
        )
    }
}

fn snapshot(
    ctrl: &CollaborationControl,
    id: SessionId,
    gen_id: u64,
    status: AgentLifecycleStatus,
) -> Value {
    let rows = ctrl.list(id, Some("scan")).unwrap();
    assert_eq!(rows.len(), 1);
    let row = &rows[0];
    assert_eq!(row.generation, gen_id);
    assert_eq!(row.status, status);
    assert!(row.summary.is_none() && row.error.is_none());
    json!(row)
}
async fn request(
    b: &ToolBinding,
    ctx: &ToolContext,
    op: &str,
    msg: &str,
    error: Option<&str>,
) -> ToolResult {
    let call = ToolCall::new(op, op, json!({"target":"scan","message":msg}));
    let r = match op {
        "send_message" => SendMessageTool(b.clone()).invoke(&call, ctx.clone()).await,
        "followup_task" => FollowupTaskTool(b.clone()).invoke(&call, ctx.clone()).await,
        "interrupt_agent" => {
            InterruptAgentTool(b.clone())
                .invoke(&call, ctx.clone())
                .await
        }
        _ => unreachable!(),
    }
    .unwrap();
    assert_eq!(r.ok, error.is_none(), "{r:?}");
    assert_eq!(r.error.as_deref(), error);
    if r.ok && op != "interrupt_agent" {
        let v = output(&r);
        assert_eq!(v["delivery"], "queued");
        assert_eq!(v["turn_started"], false);
        assert!(v.get("generation").is_none());
    }
    r
}
async fn release(ctrl: &CollaborationControl, host: Arc<Host>) {
    let notify = ctrl.session_notify(host.id).unwrap();
    let wake = notify.notified();
    tokio::pin!(wake);
    wake.as_mut().enable();
    let token = host.finish.clone();
    let weak = Arc::downgrade(&host);
    drop(host);
    assert!(weak.upgrade().is_some());
    token.cancel();
    wake.await;
    assert!(
        weak.upgrade().is_none(),
        "completed child retained its host"
    );
}

async fn exercise(mode: &'static str, interrupt_start: bool, full: bool) {
    use AgentLifecycleStatus::*;
    let id = new_session_id();
    let ctrl = CollaborationControl::default();
    let binding = ToolBinding::new(10_000, ctrl.clone());
    let log = Log::default();
    let a = Host::new(id, "A", "completed", log.clone());
    let b = Host::new(id, "B", mode, log.clone());
    let c = Host::new(id, "C", "unused", log.clone());
    let caller = c.ctx();
    let mut trace = Vec::<Value>::new();
    let padding = if full {
        MAX_OUTSTANDING_COMPLETIONS - 2
    } else {
        0
    };
    for k in 0..padding {
        let slot = ctrl.reserve(id, &format!("pad_{k}"), "explore").unwrap();
        ctrl.complete(
            id,
            &slot.path,
            1,
            Ok(AgentControlResult::new(format!("pad_{k}"), Completed)),
        );
    }
    let first = SpawnAgentTool::new(vec![role()], 10_000, ctrl.clone());
    let fresh = ToolCall::new(
        "start",
        "spawn_agent",
        json!({"task_name":"scan","agent_type":"explore","message":"work"}),
    );
    let r = first.invoke(&fresh, a.ctx()).await.unwrap();
    assert!(r.ok);
    trace.push(json!(r));
    a.entered.cancelled().await;
    trace.push(snapshot(&ctrl, id, 1, Running));
    assert_eq!(
        ctrl.attach(id, TARGET, 1, c.handle(), c.clone())
            .unwrap_err()
            .to_string(),
        "collaboration agent handle is already attached"
    );
    let ctx_b = b.ctx();
    for op in ["send_message", "followup_task", "interrupt_agent"] {
        trace.push(json!(request(&binding, &ctx_b, op, "first", None).await));
    }
    assert_eq!(
        &*log.lock().unwrap(),
        &[
            "A:spawn",
            "A:child-A:wait",
            "A:child-A:send:first",
            "A:child-A:send:first",
            "A:child-A:cancel"
        ]
    );
    release(&ctrl, a).await;
    trace.push(snapshot(&ctrl, id, 1, Completed));
    let idle = "collaboration agent '/root/scan' is idle; use followup_task to start another turn";
    trace.push(json!(
        request(&binding, &ctx_b, "send_message", "late", Some(idle)).await
    ));
    let terminal = request(&binding, &ctx_b, "interrupt_agent", "", None).await;
    assert_eq!(output(&terminal)["status"], "already_terminal");
    trace.push(json!(terminal));

    let path = FollowupTaskTool(binding.clone());
    let call = ToolCall::new(
        "resume",
        "followup_task",
        json!({"target":TARGET,"message":"next"}),
    );
    let mut f = Box::pin(path.invoke(&call, ctx_b));
    assert!(futures_util::poll!(f.as_mut()).is_pending());
    trace.push(snapshot(&ctrl, id, 2, Starting));
    ctrl.complete(id, TARGET, 1, Err(anyhow!("stale while pending")));
    trace.push(json!(
        request(
            &binding,
            &caller,
            "send_message",
            "pending",
            Some("collaboration agent '/root/scan' is still starting")
        )
        .await
    ));
    if interrupt_start {
        let intr = request(&binding, &caller, "interrupt_agent", "", None).await;
        assert_eq!(output(&intr)["status"], "interrupt_requested");
        trace.push(json!(intr));
    }
    assert_eq!(log.lock().unwrap()[5..], ["B:spawn"]);
    let attached = !matches!(mode, "drop" | "fail");
    if mode == "drop" {
        drop(f);
        trace.push(json!({"dropped":true}));
    } else {
        b.spawn.cancel();
        let res = f.await.unwrap();
        match mode {
            "fail" => assert_eq!(res.error.as_deref(), Some("B: offline")),
            "cancel_err" if interrupt_start => {
                assert_eq!(res.error.as_deref(), Some("B: already stopping"))
            }
            _ => {
                assert!(res.ok);
                assert_eq!(output(&res)["generation"], 2);
            }
        }
        trace.push(json!(res));
    }
    if attached {
        b.entered.cancelled().await;
        let mut expected = vec!["B:spawn"];
        if interrupt_start {
            expected.push("B:child-B:cancel");
        }
        expected.push("B:child-B:wait");
        assert_eq!(log.lock().unwrap()[5..], expected);
        let before = snapshot(&ctrl, id, 2, Running);
        ctrl.complete(id, TARGET, 1, Err(anyhow!("stale after B")));
        assert_eq!(before, snapshot(&ctrl, id, 2, Running));
        let old = IdleFollowup {
            path: TARGET.to_string(),
            task_name: "scan".into(),
            role: "explore".into(),
            task_id: THREAD.into(),
            generation: 2,
        };
        assert_eq!(
            ctrl.attach_followup(id, &old, c.handle(), c.clone())
                .unwrap_err()
                .to_string(),
            "collaboration follow-up generation changed before attach"
        );
        trace.push(before);
        for op in ["send_message", "followup_task"] {
            trace.push(json!(
                request(
                    &binding,
                    &caller,
                    op,
                    "second",
                    (mode == "send_err").then_some("B: mailbox busy")
                )
                .await
            ));
        }
        trace.push(json!(
            request(
                &binding,
                &caller,
                "interrupt_agent",
                "",
                (mode == "cancel_err").then_some("B: already stopping")
            )
            .await
        ));
        expected.extend([
            "B:child-B:send:second",
            "B:child-B:send:second",
            "B:child-B:cancel",
        ]);
        assert_eq!(log.lock().unwrap()[5..], expected);
        release(&ctrl, b).await;
        let state = match mode {
            "wait_err" => Errored,
            "cancelled" => Cancelled,
            _ => Completed,
        };
        trace.push(snapshot(&ctrl, id, 2, state));
        ctrl.complete(id, TARGET, 2, Err(anyhow!("duplicate")));
    } else {
        let weak = Arc::downgrade(&b);
        drop(b);
        assert!(weak.upgrade().is_none());
        assert_eq!(log.lock().unwrap()[5..], ["B:spawn"]);
        trace.push(snapshot(&ctrl, id, 1, Completed));
    }
    let end = request(&binding, &caller, "interrupt_agent", "", None).await;
    assert_eq!(output(&end)["status"], "already_terminal");
    trace.push(json!(end));
    trace.push(json!(
        request(&binding, &caller, "send_message", "end", Some(idle)).await
    ));
    let wait = WaitAgentTool(binding.clone());
    let poll = ToolCall::new("poll", "wait_agent", json!({"timeout_ms":0}));
    let mut rows = Vec::new();
    loop {
        let page = output(&wait.invoke(&poll, caller.clone()).await.unwrap());
        let updates = page["agents"].as_array().unwrap();
        assert_eq!(page["timed_out"], updates.is_empty());
        if updates.is_empty() {
            break;
        }
        assert!(updates.len() <= 8);
        rows.extend(updates.iter().cloned());
        assert!(rows.len() <= MAX_OUTSTANDING_COMPLETIONS);
    }
    assert_eq!(rows.len(), padding + 1 + usize::from(attached));
    for (k, row) in rows.iter().take(padding).enumerate() {
        assert_eq!(row["summary"], format!("pad_{k}"));
    }
    let done = &rows[padding..];
    assert_eq!(done[0]["generation"], 1);
    assert_eq!(done[0]["summary"], "done-A");
    assert_eq!(done[0]["child_thread_id"], THREAD);
    if attached {
        assert_eq!(done[1]["generation"], 2);
        if mode == "wait_err" {
            assert_eq!(done[1]["error"], "B: no result");
        } else {
            assert_eq!(done[1]["summary"], "done-B");
            assert_eq!(done[1]["child_thread_id"], THREAD);
        }
    }
    let events = log.lock().unwrap().clone();
    let record = json!({"mode":mode,"interrupt_start":interrupt_start,"padding":padding,
        "trace":trace,"events":events,"done":done});
    println!("ARCH42 {record}");
}
#[tokio::test(flavor = "current_thread")]
async fn ownership_matrix() {
    for mode in [
        "completed",
        "drop",
        "fail",
        "cancelled",
        "cancel_err",
        "send_err",
        "wait_err",
    ] {
        for interrupt in [false, true] {
            for full in [false, true] {
                tokio::time::timeout(Duration::from_secs(3), exercise(mode, interrupt, full))
                    .await
                    .unwrap();
            }
        }
    }
}
