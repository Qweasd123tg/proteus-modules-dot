use crate::{
    contracts::{AgentAddress, AgentControlMessage, CancellationToken},
    domain::ThreadId,
    mailbox::ChildMailbox,
};
use anyhow::Result;
use proteus_contracts::app_protocol::{AppSubagentSession, StdioOutput, StdioRequest};
use serde_json::json;
use std::{
    collections::{HashMap, VecDeque},
    sync::Arc,
    time::Duration,
};
use tokio::time::Instant;

#[path = "messaging.rs"]
mod messaging;
#[path = "run_turn.rs"]
mod run_turn;
#[path = "turn_test.rs"]
mod turn;
struct Config {
    timeout_ms: Option<u64>,
}
struct Role {
    config: Config,
}
struct RunnerInner {
    roles: HashMap<String, Role>,
    cancel_grace: Duration,
}
mod pool {
    pub(super) struct PooledChild {
        pub child: super::Script,
        pub used: bool,
    }
}
mod child {
    pub(super) use super::Script as ChildProcess;
}

fn message(text: &str) -> AgentControlMessage {
    AgentControlMessage::from_root(AgentAddress::child("worker").unwrap(), text).unwrap()
}
struct Health;
impl Health {
    async fn stopped(&self) -> anyhow::Error {
        std::future::pending().await
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Step {
    A,
    LateA,
    Anonymous,
    B,
    AckC,
    FinalC,
    RejectC,
    CancelWithPendingC,
    CancelAfterAckC,
    CanceledB,
    Cancel,
    CanceledA,
    CanceledD,
    MissingA,
    InvalidA,
    AckB,
    BadAckB,
    MissingB,
    FinishAndAddD,
    D,
    Wait,
}

struct Script {
    session: AppSubagentSession,
    token: CancellationToken,
    ids: Vec<String>,
    replies: VecDeque<Step>,
    cancel_target: Option<usize>,
    killed: bool,
    name: &'static str,
    mailbox: Arc<ChildMailbox>,
    budgets: Vec<(bool, bool)>,
    log: Vec<String>,
}
impl Script {
    fn output_health(&self) -> Health {
        Health
    }
    fn drain_stale_outputs(&mut self) -> Result<()> {
        Ok(())
    }
    fn session(&self) -> Option<&AppSubagentSession> {
        Some(&self.session)
    }
    fn project_thread(&self, from: ThreadId, _: ThreadId) -> ThreadId {
        from
    }
    async fn ensure_session(&mut self) -> Result<AppSubagentSession> {
        self.log.push("ensure".into());
        if self.name == "bootstrap" {
            anyhow::bail!("session failed")
        }
        Ok(self.session.clone())
    }
    async fn new_session(&mut self) -> Result<AppSubagentSession> {
        assert_eq!(self.name, "rotate");
        self.log.push("rotate".into());
        Ok(self.session.clone())
    }
    async fn set_model_configuration(&mut self, _: &crate::core::ModelConfig) -> Result<()> {
        assert_eq!(self.name, "rotate");
        self.log.push("model".into());
        Ok(())
    }
    fn set_write_budget(&mut self, until: Option<Instant>, token: Option<CancellationToken>) {
        self.budgets.push((until.is_some(), token.is_some()));
    }
    fn has_complete_write(&self) -> bool {
        self.name != "tail-stall"
    }
    async fn kill(&mut self) {
        assert!(!self.killed);
        self.log.push("kill".into());
        self.killed = true;
    }
    async fn send(&mut self, request: &StdioRequest) -> Result<()> {
        match request {
            StdioRequest::Send {
                id: Some(id),
                text,
                images,
                ..
            } => {
                assert!(images.is_empty() && !self.ids.contains(id));
                let label = ["A", "B", "C", "D"][self.ids.len()];
                let expected = if label == "A" {
                    label.to_string()
                } else {
                    message(label).model_text()
                };
                assert_eq!(text, &expected);
                self.ids.push(id.clone());
                self.log.push(format!("send-{label}"));
                match (self.name, label) {
                    ("first-write", "A") | ("continuation-write", "B") | ("tail-write", "C") => {
                        anyhow::bail!("{label} write failed")
                    }
                    ("tail-stall", "C") => return std::future::pending().await,
                    _ => {}
                }
            }
            StdioRequest::Cancel {
                id: None,
                target_id,
            } => {
                let i = self.ids.iter().position(|id| id == target_id).unwrap();
                self.log.push(format!("cancel-{}", ["A", "B", "C", "D"][i]));
                assert!(self.cancel_target.replace(i).is_none());
            }
            _ => panic!("unexpected request: {request:?}"),
        }
        Ok(())
    }
    async fn next_output(&mut self) -> Result<Option<StdioOutput>> {
        use Step::*;
        // A mailbox notification can interrupt the read once. An unfinished read
        // cannot consume the next frame; the pending gate is released by Cancel.
        if self.replies.front() == Some(&Wait) {
            if self.cancel_target.is_none() {
                return std::future::pending().await;
            }
            self.replies.pop_front();
        }
        let step = self.replies.pop_front().expect("no unscripted reads");
        self.log.push(format!("recv-{step:?}"));
        let result = |text: &str| Some(json!({"text": text, "metadata": null}));
        let ack = || Some(json!({"queued":true,"accepted":true}));
        let (index, ok, output) = match step {
            A => (Some(0_usize), true, result("A")),
            LateA | CancelWithPendingC => (Some(0), false, None),
            Anonymous | Cancel => (None, true, None),
            B => (Some(1), true, result("B")),
            AckC | CancelAfterAckC => (Some(2), true, ack()),
            FinalC => (Some(2), true, result("C")),
            RejectC => (Some(2), false, None),
            CanceledA | CanceledB | CanceledD => {
                let i = if step == CanceledA {
                    0
                } else if step == CanceledB {
                    1
                } else {
                    3
                };
                assert_eq!(self.cancel_target, Some(i));
                (Some(i), false, None)
            }
            MissingA => (Some(0), true, None),
            InvalidA => (Some(0), true, Some(json!(null))),
            AckB => (Some(1), true, ack()),
            BadAckB => (Some(1), true, Some(json!({"queued":true,"accepted":false}))),
            MissingB => (Some(1), true, None),
            FinishAndAddD => {
                assert_eq!(self.mailbox.enqueue(message("D"))?, 1);
                (Some(1), true, result("B"))
            }
            D => (Some(3), true, result("D")),
            Wait => unreachable!(),
        };
        if matches!(step, Cancel | CancelWithPendingC | CancelAfterAckC) {
            self.token.cancel();
        }
        Ok(Some(StdioOutput::Response {
            id: index.map(|i| self.ids[i].clone()),
            ok,
            output,
            error: (!ok).then(|| "rejected".to_owned()),
        }))
    }
}
