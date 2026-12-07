// This bounded, serial witness only supplies the external host; it uses the real tools.
use super::*;
use crate::contracts::{AgentControlResult, ExecutionAttribution};
use crate::domain::{AgentTask, new_call_id, new_execution_id, new_session_id, new_thread_id};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
#[derive(Debug)]
struct Peer { session: SessionId, refuse: AtomicBool, calls: AtomicUsize }
#[async_trait]
impl AgentControlToolHost for Peer {
    fn session_id(&self) -> Option<SessionId> { Some(self.session) }
    async fn run_agent(&self, _: AgentControlRequest) -> Result<AgentControlResult> { unreachable!() }
    async fn spawn_agent(&self, _: AgentControlRequest) -> Result<AgentControlHandle> {
        self.calls.fetch_add(1, Ordering::Relaxed);
        if self.refuse.load(Ordering::Relaxed) { anyhow::bail!("peer unavailable") }
        Ok(AgentControlHandle::new(new_call_id(), "reader", new_thread_id()))
    }
    async fn wait_agent(&self, h: &AgentControlHandle) -> Result<AgentControlResult> {
        Ok(AgentControlResult::new("done", AgentLifecycleStatus::Completed)
            .with_child_thread_id(h.child_thread_id).with_metadata(json!({"resumable":true})))
    }
}
pub(in super::super) async fn run() {
    let ctl = CollaborationControl::default();
    let peer=Arc::new(Peer{session:new_session_id(),refuse:AtomicBool::new(true),calls:AtomicUsize::new(0)});
    let mut ctx=ToolContext::new(std::env::current_dir().unwrap(), ExecutionAttribution::detached(new_execution_id()));
    ctx.task=Some(AgentTask::new("parent",ctx.cwd.clone())); ctx.agent_control=Some(peer.clone());
    let spawn=SpawnAgentTool::new(vec![AgentProfile::new("reader","reader").with_parallel_safe(true)],1000,ctl.clone());
    let follow=FollowupTaskTool::new(1000,ctl.clone()); let wait=WaitAgentTool::new(1000,ctl.clone());
    let sc=ToolCall::new(new_call_id(),"spawn_agent",json!({"task_name":"sample","message":"sum","agent_type":"reader"}));
    let fc=ToolCall::new(new_call_id(),"followup_task",json!({"target":"/root/sample","message":"sum again"}));
    let wc=ToolCall::new(new_call_id(),"wait_agent",json!({"timeout_ms":1000}));
    let first=spawn.invoke(&sc,ctx.clone()).await.unwrap(); assert!(!first.ok && first.error.unwrap().contains("peer unavailable"));
    let a=crate::RELEASES.load(Ordering::Relaxed);
    peer.refuse.store(false,Ordering::Relaxed);
    assert!(spawn.invoke(&sc,ctx.clone()).await.unwrap().ok);
    let ready=wait.invoke(&wc,ctx.clone()).await.unwrap(); let r:Value=serde_json::from_str(&ready.output).unwrap();
    assert_eq!(r["agents"][0]["status"],"completed");
    let mut empty=ctx.clone();empty.task=None;
    let absent=follow.invoke(&fc,empty).await.unwrap(); assert!(!absent.ok && absent.error.unwrap().contains("requires current AgentTask"));
    let b=crate::ABORTS.load(Ordering::Relaxed);
    peer.refuse.store(true,Ordering::Relaxed);
    let fail=follow.invoke(&fc,ctx.clone()).await.unwrap();assert!(!fail.ok && fail.error.unwrap().contains("peer unavailable"));
    let c=crate::ABORTS.load(Ordering::Relaxed)-b;
    peer.refuse.store(false,Ordering::Relaxed);
    let ok=follow.invoke(&fc,ctx.clone()).await.unwrap();assert!(ok.ok);
    let json:Value=serde_json::from_str(&ok.output).unwrap();assert_eq!(json["generation"],2);
    let ready=wait.invoke(&wc,ctx).await.unwrap(); let r:Value=serde_json::from_str(&ready.output).unwrap(); assert_eq!(r["agents"][0]["status"],"completed");
    assert_eq!(peer.calls.load(Ordering::Relaxed),4);
    println!("{{\"fresh_rollback\":{a},\"missing_task_rollback\":{b},\"followup_host_error_rollback\":{c},\"final_generation\":2,\"host_calls\":4}}");
}
