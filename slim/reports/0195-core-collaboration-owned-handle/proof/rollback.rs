// Laboratory-only tests; append "mod rollback;" to collaboration/tests.rs.
// Only traces are added to a separate counted copy; the exact copy has no product edits.
use super::*;
use crate::core::agent_control::history::HistoryRetention;

pub(crate) static LOG: Mutex<Vec<&'static str>> = Mutex::new(Vec::new());
pub(crate) fn mark(step: &'static str) {
    LOG.lock().unwrap().push(step);
}
fn take() -> Vec<&'static str> {
    std::mem::take(&mut *LOG.lock().unwrap())
}
fn child() -> AgentControlHandle {
    AgentControlHandle::new(
        "fixture",
        "explore",
        "11111111-2222-4333-8444-555555555555".parse().unwrap(),
    )
}
fn answer(summary: &str) -> AgentControlResult {
    AgentControlResult::new(summary, AgentLifecycleStatus::Completed)
        .with_child_thread_id(child().child_thread_id)
        .with_metadata(json!({"resumable": true}))
}
struct Fixture {
    id: SessionId,
    ctrl: CollaborationControl,
    token: HistoryRetention,
    mode: &'static str,
    requests: Mutex<Vec<Value>>,
}
#[async_trait]
impl AgentControlToolHost for Fixture {
    fn session_id(&self) -> Option<SessionId> {
        Some(self.id)
    }
    async fn run_agent(&self, _: AgentControlRequest) -> Result<AgentControlResult> {
        unreachable!("unexpected synchronous run")
    }
    async fn spawn_agent(&self, req: AgentControlRequest) -> Result<AgentControlHandle> {
        mark("spawn");
        self.requests.lock().unwrap().push(json!({
            "role":req.role, "prompt":req.prompt, "description":req.description, "metadata":req.metadata
        }));
        let row = self.ctrl.list(self.id, Some("scan"))?.remove(0);
        assert_eq!(row.status, AgentLifecycleStatus::Starting);
        match self.mode {
            "fail" => return Err(anyhow!("offline").context("fixture")),
            "expired" => {
                self.token.expire();
                return Err(anyhow!("expired backend"));
            }
            "drop_before" => return std::future::pending().await,
            "cancel_ok" | "cancel_err" | "drop_after" => {
                mark("interrupt");
                let pending = self.ctrl.request_interrupt(self.id, "scan")?;
                assert!(!pending.terminal && pending.owned_handle.is_none());
            }
            "ok" => (),
            _ => panic!("unexpected spawn in {}", self.mode),
        }
        Ok(child())
    }
    async fn cancel_agent(&self, handle: &AgentControlHandle) -> Result<()> {
        assert_eq!(handle.spawn_id, child().spawn_id);
        mark("cancel");
        match self.mode {
            "drop_after" => return std::future::pending().await,
            "cancel_err" => return Err(anyhow!("cancel rejected")),
            "cancel_ok" => (),
            _ => panic!("unexpected cancel"),
        }
        Ok(())
    }
    async fn wait_agent(&self, handle: &AgentControlHandle) -> Result<AgentControlResult> {
        assert_eq!(handle.child_thread_id, child().child_thread_id);
        mark("wait");
        Ok(answer("latest"))
    }
}

async fn exercise(resume: bool, mode: &'static str) {
    let id = new_session_id();
    let ctrl = CollaborationControl::default();
    let token = HistoryRetention::new();
    let previous = Arc::new(TestHost::new(id));
    let active = Arc::new(Fixture {
        id,
        ctrl: ctrl.clone(),
        token: token.clone(),
        mode,
        requests: Mutex::new(Vec::new()),
    });
    if resume {
        let prior = ctrl.reserve(id, "scan", "explore").unwrap();
        ctrl.bind_history(id, &prior.path, token);
        ctrl.attach(id, &prior.path, 1, child(), previous.clone())
            .unwrap();
        if mode != "queued" {
            ctrl.complete(id, &prior.path, 1, Ok(answer("old")));
        }
    }
    let mut ctx = context(previous.clone());
    ctx.agent_control = Some(active.clone());
    if mode == "no_task" {
        ctx.task = None;
    }
    let message = if mode == "blank" { " " } else { "дальше" };
    let (tool, request): (Box<dyn Tool>, ToolCall) = if resume {
        (
            Box::new(FollowupTaskTool(ToolBinding::new(10_000, ctrl.clone()))),
            ToolCall::new(
                "probe",
                "followup_task",
                json!({"target":"scan","message":message}),
            ),
        )
    } else {
        (
            Box::new(SpawnAgentTool::new(vec![role()], 10_000, ctrl.clone())),
            ToolCall::new(
                "probe",
                "spawn_agent",
                json!({"task_name":"scan","agent_type":"explore","message":message}),
            ),
        )
    };
    let subscribed = ctrl.session_notify(id).unwrap();
    let notified = subscribed.notified();
    tokio::pin!(notified);
    notified.as_mut().enable();
    take();
    let result = {
        let mut fut = Box::pin(tool.invoke(&request, ctx));
        if matches!(mode, "drop_after" | "drop_before") {
            assert!(futures_util::poll!(fut.as_mut()).is_pending());
            mark("drop_future");
            drop(fut);
            json!({"dropped":true})
        } else {
            match fut.await {
                Ok(r) => {
                    assert_eq!(r.ok, matches!(mode, "ok" | "cancel_ok" | "queued"));
                    if mode == "expired" {
                        assert_eq!(
                            r.error.as_deref(),
                            Some("collaboration agent '/root/scan' has no resumable task id")
                        );
                    }
                    if mode == "fail" {
                        assert_eq!(r.error.as_deref(), Some("fixture: offline"));
                    }
                    json!({"result":r})
                }
                Err(e) => {
                    assert!(!resume && mode == "cancel_err");
                    json!({"outer_error":format!("{e:#}")})
                }
            }
        }
    };
    mark("returned");
    let pre = ctrl.list(id, Some("scan")).unwrap();
    let handed = matches!(mode, "ok" | "cancel_ok" | "cancel_err" | "drop_after");
    if handed {
        assert_eq!(pre[0].status, AgentLifecycleStatus::Running);
        assert_eq!(pre[0].generation, if resume { 2 } else { 1 });
        tokio::time::timeout(Duration::from_secs(1), notified)
            .await
            .unwrap();
    } else if resume {
        assert_eq!(pre[0].generation, 1);
        if mode == "queued" {
            assert_eq!(pre[0].status, AgentLifecycleStatus::Running);
            assert_eq!(previous.messages.lock().unwrap().len(), 1);
        } else {
            assert_eq!(pre[0].status, AgentLifecycleStatus::Completed);
            assert_eq!(pre[0].child_thread_id.is_none(), mode == "expired");
        }
    } else {
        assert!(pre.is_empty());
    }
    let post = ctrl.list(id, Some("scan")).unwrap();
    let done = ctrl.drain_completions(id).unwrap();
    assert_eq!(
        done.len(),
        usize::from(handed) + usize::from(resume && mode != "queued")
    );
    if resume && mode != "queued" {
        assert_eq!(done[0].summary.as_deref(), Some("old"));
        assert_eq!(done[0].generation, 1);
        assert_eq!(done[0].child_thread_id.is_none(), mode == "expired");
    }
    if handed {
        assert_eq!(post[0].status, AgentLifecycleStatus::Completed);
        assert_eq!(done.last().unwrap().summary.as_deref(), Some("latest"));
    }
    assert!(ctrl.drain_completions(id).unwrap().is_empty());
    let trace = take();
    let row = json!({
        "resume":resume,"mode":mode,"result":result,
        "calls":active.requests.lock().unwrap().clone(),"queued":previous.messages.lock().unwrap().clone(),
        "pre":pre,"post":post,"done":done,"trace":trace,
    });
    println!("ARCH36 {row}");
}
#[tokio::test(flavor = "current_thread")]
async fn launch_rollback_matrix() {
    for resume in [false, true] {
        for mode in [
            "blank",
            "fail",
            "drop_before",
            "ok",
            "cancel_ok",
            "cancel_err",
            "drop_after",
        ] {
            exercise(resume, mode).await;
        }
    }
    for mode in ["no_task", "expired", "queued"] {
        exercise(true, mode).await;
    }
}
