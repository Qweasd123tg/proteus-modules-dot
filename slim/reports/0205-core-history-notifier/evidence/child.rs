// Synthetic stdio peer only. No process, filesystem reads or IPC.
use crate::{
    contracts::CancellationToken,
    core::ModelConfig,
    domain::{SessionId, ThreadId, new_session_id},
};
use anyhow::Result;
use proteus_contracts::app_protocol::{AppSubagentSession, StdioOutput, StdioRequest};
use serde_json::json;
use std::path::Path;
use tokio::time::Instant;

pub(super) struct OutputHealth;
impl OutputHealth {
    pub(super) async fn stopped(&self) -> anyhow::Error {
        std::future::pending().await
    }
}

pub(super) struct ChildProcess {
    session: AppSubagentSession,
    reply: Option<StdioOutput>,
    alive: bool,
}
impl ChildProcess {
    pub(super) fn test_fixture() -> Self {
        Self {
            session: AppSubagentSession {
                session_id: new_session_id(),
                session_dir: "synthetic".into(),
            },
            reply: None,
            alive: true,
        }
    }
    pub(super) fn spawn(
        _: &Path,
        _: &str,
        _: &[String],
        _: &Path,
        _: SessionId,
        _: u64,
    ) -> Result<Self> {
        Ok(Self::test_fixture())
    }
    pub(super) fn is_alive(&mut self) -> bool {
        self.alive
    }
    pub(super) async fn kill(&mut self) {
        self.alive = false;
    }
    pub(super) fn output_health(&self) -> OutputHealth {
        OutputHealth
    }
    pub(super) fn set_write_budget(&mut self, _: Option<Instant>, _: Option<CancellationToken>) {}
    pub(super) fn has_complete_write(&self) -> bool {
        true
    }
    pub(super) fn drain_stale_outputs(&mut self) -> Result<()> {
        assert!(self.reply.is_none());
        Ok(())
    }
    pub(super) fn session(&self) -> Option<&AppSubagentSession> {
        Some(&self.session)
    }
    pub(super) fn project_thread(&self, source: ThreadId, _: ThreadId) -> ThreadId {
        source
    }
    pub(super) async fn ensure_session(&mut self) -> Result<AppSubagentSession> {
        Ok(self.session.clone())
    }
    pub(super) async fn new_session(&mut self) -> Result<AppSubagentSession> {
        self.session.session_id = new_session_id();
        Ok(self.session.clone())
    }
    pub(super) async fn set_model_configuration(&mut self, _: &ModelConfig) -> Result<()> {
        unreachable!("no model in the history fixture")
    }
    pub(super) async fn send(&mut self, request: &StdioRequest) -> Result<()> {
        let StdioRequest::Send {
            id: Some(id), text, ..
        } = request
        else {
            panic!("unexpected peer request: {request:?}")
        };
        assert!(self.alive && self.reply.is_none());
        self.reply = Some(StdioOutput::Response {
            id: Some(id.clone()),
            ok: true,
            output: Some(json!({"text":text,"metadata":null})),
            error: None,
        });
        Ok(())
    }
    pub(super) async fn next_output(&mut self) -> Result<Option<StdioOutput>> {
        Ok(Some(self.reply.take().expect("one response per Send")))
    }
}
