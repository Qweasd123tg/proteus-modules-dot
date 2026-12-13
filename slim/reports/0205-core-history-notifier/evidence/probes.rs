use super::*;
use crate::domain::{AgentTask, SessionId, ThreadId, ToolResult, new_call_id, new_execution_id};
use serde_json::{Value, json};

fn config(cap: usize) -> AgentControlConfig {
    serde_json::from_value(json!({"binary":proteus_binary(),"surface":"collaboration","max_idle_processes":cap,
        "roles":[{"name":"helper","description":"fixture","config":"synthetic","parallel_safe":true}]
    })).unwrap()
}

struct Host {
    tools: ToolRegistry,
    ctx: ToolContext,
    events: Arc<InMemoryEventStore>,
    sid: SessionId,
}
impl Host {
    fn new(cap: usize, existing: Option<SessionId>) -> Self {
        let runtime = AgentControlRuntime::from_config(&config(cap)).unwrap();
        let mut tools = ToolRegistry::new();
        runtime.register_tools(&mut tools, 5000).unwrap();
        let events = Arc::new(InMemoryEventStore::new());
        let mut context = test_runtime_context(events.clone());
        if let Some(sid) = existing {
            context.session_id = sid;
        }
        context.agent_control = runtime.service();
        let cwd = std::env::current_dir().unwrap();
        let mut ctx = ToolContext::new(
            cwd.clone(),
            ExecutionAttribution::detached(new_execution_id()),
        );
        ctx.task = Some(AgentTask::new("delegate", cwd));
        ctx.agent_control = agent_control::bind_tool_host(&context, CancellationToken::new());
        assert!(ctx.agent_control.is_some());
        Self {
            tools,
            ctx,
            events,
            sid: context.session_id,
        }
    }
    async fn invoke(&self, name: &str, args: Value) -> ToolResult {
        let call = ToolCall::new(new_call_id(), name, args);
        self.tools
            .get(name)
            .unwrap()
            .invoke(&call, self.ctx.clone())
            .await
            .unwrap()
    }
    async fn launch(&self, name: &str) -> ToolResult {
        self.invoke(
            "spawn_agent",
            json!({"task_name":name,"agent_type":"helper","message":"fresh"}),
        )
        .await
    }
    async fn resume(&self, name: &str) -> ToolResult {
        self.invoke("followup_task", json!({"target":name,"message":"more"}))
            .await
    }
    async fn wait(&self, generation: u64) -> Option<ThreadId> {
        let result = self.invoke("wait_agent", json!({"timeout_ms":3000})).await;
        assert!(result.ok, "{result:?}");
        let wait: AgentWaitSnapshot = serde_json::from_str(&result.output).unwrap();
        assert!(!wait.timed_out);
        assert_eq!(wait.agents.len(), 1);
        assert_eq!(wait.agents[0].generation, generation);
        assert_eq!(wait.agents[0].status, AgentLifecycleStatus::Completed);
        wait.agents[0].child_thread_id
    }
    async fn list(&self, name: &str) -> AgentListSnapshot {
        let result = self
            .invoke("list_agents", json!({"path_prefix":name}))
            .await;
        assert!(result.ok, "{result:?}");
        serde_json::from_str(&result.output).unwrap()
    }
    async fn expired(&self, name: &str) {
        let old = self.list(name).await;
        assert_eq!(old.agents.len(), 1);
        assert_eq!(old.agents[0].status, AgentLifecycleStatus::Completed);
        assert_eq!(old.agents[0].child_thread_id, None);
        let prior = self.events.envelopes().await;
        let rejected = self.resume(name).await;
        assert!(!rejected.ok);
        assert_eq!(
            rejected.error.unwrap(),
            format!("collaboration agent '/root/{name}' has no resumable task id")
        );
        assert_eq!(
            self.events.envelopes().await,
            prior,
            "expired task reached the peer"
        );
    }
}

#[tokio::test]
async fn same_name_by_parent_and_rebuild_after_pool_drop() {
    let a = Host::new(1, None);
    let b = Host::new(1, None);
    assert_ne!(a.sid, b.sid);
    assert!(a.launch("worker").await.ok);
    let id_a = a.wait(1).await.unwrap();
    assert!(b.launch("worker").await.ok);
    let id_b = b.wait(1).await.unwrap();
    assert_ne!(id_a, id_b);
    assert!(a.resume("worker").await.ok);
    assert_eq!(a.wait(2).await, Some(id_a));
    let sid = a.sid;
    let events_a = a.events.clone();
    drop(a);
    tokio::task::yield_now().await;
    let rebuilt = Host::new(1, Some(sid));
    rebuilt.expired("worker").await;
    assert!(rebuilt.events.envelopes().await.is_empty());
    assert_eq!(b.list("worker").await.agents[0].child_thread_id, Some(id_b));
    assert!(b.resume("worker").await.ok);
    assert_eq!(b.wait(2).await, Some(id_b));
    let expected = ["start", "bind", "finish"].repeat(2);
    assert_eq!(events_a.envelopes().await, expected);
    assert_eq!(b.events.envelopes().await, expected);
    println!(
        "ARCH49 parents=2 refresh=idle-drop reloaded-expired=true other=retained traces={expected:?}"
    );
}

#[tokio::test]
async fn failed_started_event_prevents_attach_and_same_target_retries() {
    let host = Host::new(1, None);
    host.events.fail_first.store(true, Ordering::SeqCst);
    let failed = host.launch("retry").await;
    assert!(!failed.ok);
    assert_eq!(failed.error.as_deref(), Some("fixture start rejected"));
    assert_eq!(host.events.envelopes().await, ["start"]);
    assert!(host.list("retry").await.agents.is_empty());
    assert!(host.launch("retry").await.ok);
    let retained = host.wait(1).await.unwrap();
    host.events.fail_first.store(true, Ordering::SeqCst);
    let failed = host.resume("retry").await;
    assert!(!failed.ok);
    assert_eq!(failed.error.as_deref(), Some("fixture start rejected"));
    assert_eq!(
        host.list("retry").await.agents[0].child_thread_id,
        Some(retained)
    );
    assert!(host.resume("retry").await.ok);
    assert_eq!(host.wait(2).await, Some(retained));
    let log = host.events.envelopes().await;
    assert_eq!(log, ["start", "start", "bind", "finish"].repeat(2));
    println!("ARCH49 retry=fresh-and-resume retained=true events={log:?}");
}

#[tokio::test]
async fn zero_idle_does_not_keep_history() {
    let host = Host::new(0, None);
    assert!(host.launch("lost").await.ok);
    assert_eq!(host.wait(1).await, None);
    host.expired("lost").await;
    let log = host.events.envelopes().await;
    assert_eq!(log, ["start", "bind", "finish"]);
    println!("ARCH49 idle-cap=0 expired=true events={log:?}");
}

#[tokio::test]
async fn disabled_bare_and_invalid_target_paths() {
    assert!(
        AgentControlRuntime::from_config(&AgentControlConfig::default())
            .unwrap()
            .service()
            .is_none()
    );
    let mut cfg = config(1);
    cfg.surface = AgentControlSurface::None;
    let runtime = AgentControlRuntime::from_config(&cfg).unwrap();
    let service = runtime.service().unwrap();
    let events = Arc::new(InMemoryEventStore::new());
    let context = test_runtime_context(events.clone());
    let req = || {
        AgentControlRequest::new(
            "helper",
            "bare",
            AgentTask::new("work", std::env::current_dir().unwrap()),
        )
    };
    for (meta, error) in [
        (
            json!({"control_plane_owned":true}),
            "collaboration-owned agent requires agent_control_target",
        ),
        (
            json!({"agent_control_target":"/root/bare"}),
            "agent_control_target requires control_plane_owned=true",
        ),
    ] {
        let err = service
            .spawn(req().with_metadata(meta), context.clone())
            .await
            .unwrap_err();
        assert_eq!(err.to_string(), error);
    }
    assert!(events.envelopes().await.is_empty());
    let first = service.run(req(), context.clone()).await.unwrap();
    let id = first.child_thread_id.unwrap();
    let resumed = service
        .run(
            req().with_metadata(json!({"task_id":id.to_string()})),
            context,
        )
        .await
        .unwrap();
    assert_eq!(resumed.child_thread_id, Some(id));
    assert_eq!(resumed.summary, "bare");
    let log = events.envelopes().await;
    assert_eq!(log, ["start", "bind", "finish"].repeat(2));
    println!("ARCH49 disabled=true invalid=2 unnamed-resume=true events={log:?}");
}

#[tokio::test]
async fn completed_but_not_yet_read_never_repromotes_old_history() {
    async fn finish_without_wait(host: &Host, name: &str) -> ThreadId {
        assert!(host.launch(name).await.ok);
        tokio::time::timeout(std::time::Duration::from_secs(3), async {
            loop {
                let list = host.list(name).await;
                assert_eq!(list.agents.len(), 1);
                if list.agents[0].status == AgentLifecycleStatus::Completed {
                    return list.agents[0].child_thread_id.unwrap();
                }
                tokio::task::yield_now().await;
            }
        })
        .await
        .unwrap()
    }
    let host = Host::new(8, None);
    let old = finish_without_wait(&host, "prior").await;
    let next = finish_without_wait(&host, "next").await;
    assert_ne!(old, next);
    let result = host.invoke("wait_agent", json!({"timeout_ms":0})).await;
    assert!(result.ok);
    let wait: AgentWaitSnapshot = serde_json::from_str(&result.output).unwrap();
    assert_eq!(wait.agents.len(), 2);
    assert_eq!(wait.agents[0].task_name, "prior");
    assert_eq!(wait.agents[0].child_thread_id, None);
    assert_eq!(wait.agents[1].task_name, "next");
    assert_eq!(wait.agents[1].child_thread_id, Some(next));
    assert!(
        wait.agents
            .iter()
            .all(|agent| agent.status == AgentLifecycleStatus::Completed)
    );
    host.expired("prior").await;
    let log = host.events.envelopes().await;
    assert_eq!(log, ["start", "bind", "finish"].repeat(2));
    println!("ARCH49 wait-after-expiry=prior:none,next:current events={log:?}");
}
