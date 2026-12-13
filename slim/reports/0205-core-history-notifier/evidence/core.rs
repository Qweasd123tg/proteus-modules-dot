use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, path::PathBuf};
pub type ProviderProfileConfig = ();
pub type ModelConfig = ();
include!("config_slice.rs");
mod agent_control;

use crate::{
    contracts::*,
    domain::{
        ContextBundle, Event, EventEnvelope, PolicyDecision, ReasoningConfig, ToolCall,
        new_session_id, new_thread_id, new_turn_id,
    },
};
use agent_control::AgentControlRuntime;
use anyhow::Result;
use async_trait::async_trait;
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
mod collaboration;
mod probes;

fn proteus_binary() -> PathBuf {
    "synthetic-not-executable".into()
}

#[derive(Default)]
struct InMemoryEventStore {
    fail_first: AtomicBool,
    trace: Mutex<Vec<&'static str>>,
}
impl InMemoryEventStore {
    fn new() -> Self {
        Self::default()
    }
    async fn envelopes(&self) -> Vec<&'static str> {
        self.trace.lock().unwrap().clone()
    }
}
#[async_trait]
impl EventSink for InMemoryEventStore {
    async fn append(&self, e: EventEnvelope) -> Result<()> {
        let name = match e.event {
            Event::SubagentStarted { .. } => "start",
            Event::SubagentSessionBound { .. } => "bind",
            Event::SubagentFinished { .. } => "finish",
            other => panic!("unexpected event: {other:?}"),
        };
        self.trace.lock().unwrap().push(name);
        if name == "start" && self.fail_first.swap(false, Ordering::SeqCst) {
            anyhow::bail!("fixture start rejected")
        }
        Ok(())
    }
}
struct Unused;
#[async_trait]
impl ApprovalTransport for Unused {
    fn can_request_approval(&self) -> bool {
        false
    }
    async fn request_approval(&self, _: ApprovalRequest) -> Result<ApprovalResponse> {
        unreachable!()
    }
}
#[async_trait]
impl ApprovalPolicy for Unused {
    fn evaluate(&self, _: &ToolCall, _: &PolicyContext) -> PolicyDecision {
        unreachable!()
    }
    fn evaluate_visibility(&self, _: &PolicyVisibilityContext) -> PolicyDecision {
        unreachable!()
    }
}
#[async_trait]
impl UserInputTransport for Unused {
    fn can_request_user_input(&self) -> bool {
        false
    }
    async fn request_user_input(&self, _: UserInputRequest) -> Result<UserInputResponse> {
        unreachable!()
    }
}
#[async_trait]
impl ContextBuilder for Unused {
    async fn build(&self, _: ContextBuildInput) -> Result<ContextBundle> {
        unreachable!()
    }
}
#[async_trait]
impl ContextPreparation for Unused {
    async fn prepare(&self, _: ContextPreparationInput) -> Result<ContextPreparationResult> {
        unreachable!()
    }
}
fn test_runtime_context(events: Arc<InMemoryEventStore>) -> AgentWorkflowContext {
    let execution = ExecutionContext::new(
        ExecutionScope::fresh(CancellationToken::new()),
        30_000,
        None,
        ToolRegistry::new(),
        Arc::new(Unused),
        Arc::new(Unused),
    );
    AgentWorkflowContext::new(
        execution,
        new_session_id(),
        new_thread_id(),
        new_turn_id(),
        None,
        ReasoningConfig::default(),
        30_000,
        Arc::new(EventEmitter::new(events)),
        Arc::new(Unused),
        Arc::new(Unused),
        Arc::new(Unused),
        None,
    )
}
#[tokio::test]
async fn upstream_case() {
    let cwd = std::env::current_dir().unwrap();
    collaboration::fresh_task_expires_facade_history(
        std::path::Path::new("synthetic-config"),
        &cwd,
    )
    .await;
}
