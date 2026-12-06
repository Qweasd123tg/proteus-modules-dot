//! Passive reconstruction of the admitted ordered history slice.
//! Called only after the physical carrier has verified its complete sealed
//! prefix against an independent receipt. This does not validate or recreate
//! a complete session, dispatch a tool, or interpret a deferred hook.

use std::collections::{HashMap, HashSet};

use anyhow::{Context, Result, bail, ensure};
use proteus_contracts::{
    contracts::{OperationOwner, WorkflowToolResultBinding},
    domain::{
        CallId, ExecutionId, MessageId, PartId, RecordId, SessionId, ThreadId, ToolCall,
        ToolResult, TurnId,
    },
    model_standard::{CanonicalMessage, PartScope},
};
use proteus_conversation::{HistoryMutation, ToolFactPayload};
use proteus_session_semantics::HistoryCapture;
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct OrderedHistoryRow {
    session_id: SessionId,
    record_id: RecordId,
    session_seq: u64,
    #[serde(rename = "timestamp_ms")]
    _timestamp_ms: i64,
    execution_id: Option<ExecutionId>,
    thread_id: Option<ThreadId>,
    turn_id: Option<TurnId>,
    source_record_sha256: String,
    payload: Payload,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Payload {
    TurnOpened {
        base_history_revision: u64,
    },
    History {
        previous_revision: u64,
        new_revision: u64,
        mutation: HistoryMutation,
        messages: Vec<CanonicalMessage>,
        bindings: Vec<WorkflowToolResultBinding>,
    },
    Tool {
        fact: ToolFactPayload,
    },
    Deferred {
        source_kind: String,
    },
}

type ThreadTurn = (ThreadId, TurnId);

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct Owner {
    execution: ExecutionId,
    thread_turn: Option<ThreadTurn>,
}

struct Turn {
    thread: ThreadId,
    execution: ExecutionId,
    settled: bool,
}

struct Call {
    owner: Owner,
    approval: Option<ToolCall>,
    resolved: bool,
    completed: bool,
}

#[derive(Default)]
struct Capture {
    owner: Option<ThreadTurn>,
    suffix: HistoryCapture,
}

#[derive(Default)]
struct ActiveIds {
    messages: HashSet<MessageId>,
    parts: HashSet<PartId>,
}

impl ActiveIds {
    fn append(&mut self, messages: &[CanonicalMessage]) -> Result<()> {
        for message in messages {
            ensure!(
                self.messages.insert(message.id),
                "duplicate active history message ID"
            );
            for part in &message.parts {
                ensure!(
                    part.scope == PartScope::Conversation && self.parts.insert(part.part_id),
                    "invalid or duplicate active history part"
                );
            }
        }
        Ok(())
    }
}

#[derive(Default)]
struct Fold {
    rows: u64,
    revision: u64,
    records: HashSet<RecordId>,
    history: Vec<CanonicalMessage>,
    ids: ActiveIds,
    capture: Capture,
    turns: HashMap<TurnId, Turn>,
    executions: HashSet<ExecutionId>,
    detached: HashSet<ExecutionId>,
    calls: HashMap<CallId, Call>,
    pending: HashMap<Owner, HashMap<CallId, ToolResult>>,
}

pub struct PassiveHistory {
    session_id: SessionId,
    valid: bool,
    fold: Fold,
}

impl PassiveHistory {
    pub fn new(session_id: SessionId) -> Self {
        Self {
            session_id,
            valid: true,
            fold: Fold::default(),
        }
    }

    pub fn push(&mut self, row: OrderedHistoryRow) -> Result<()> {
        ensure!(self.valid, "discard rejected passive history");
        let seq = row.session_seq;
        let result = self
            .fold
            .push(self.session_id, row)
            .with_context(|| format!("ordered history at source sequence {seq}"));
        self.valid = result.is_ok();
        result
    }

    pub fn finish(
        self,
        expected_last_seq: u64,
        expected_revision: u64,
    ) -> Result<Vec<CanonicalMessage>> {
        ensure!(
            self.valid
                && self.fold.rows == expected_last_seq
                && self.fold.revision == expected_revision,
            "reconstituted history boundary does not match the receipt"
        );
        Ok(self.fold.history)
    }
}

impl Fold {
    fn push(&mut self, session: SessionId, row: OrderedHistoryRow) -> Result<()> {
        ensure!(
            row.session_id == session
                && self.rows.checked_add(1) == Some(row.session_seq)
                && self.records.insert(row.record_id),
            "invalid source row order/session/identity"
        );
        ensure!(
            row.source_record_sha256.len() == 64
                && row
                    .source_record_sha256
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
            "invalid source row fingerprint"
        );
        let pair = row.thread_id.zip(row.turn_id);
        match row.payload {
            Payload::TurnOpened {
                base_history_revision,
            } => {
                let (thread, turn) = pair.context("opened turn needs root attribution")?;
                let execution = row.execution_id.context("opened turn needs execution ID")?;
                ensure!(
                    base_history_revision == self.revision
                        && !self.turns.contains_key(&turn)
                        && !self.detached.contains(&execution)
                        && self.executions.insert(execution),
                    "invalid opened turn revision or identity"
                );
                self.turns.insert(
                    turn,
                    Turn {
                        thread,
                        execution,
                        settled: false,
                    },
                );
                self.capture = Capture::default();
            }
            Payload::History {
                previous_revision,
                new_revision,
                mutation,
                messages,
                bindings,
            } => {
                ensure!(
                    row.execution_id.is_none()
                        && previous_revision == self.revision
                        && new_revision == previous_revision.saturating_add(1),
                    "invalid history revision or execution attribution"
                );
                if row.turn_id.is_some() {
                    self.root(pair)?;
                }
                match mutation {
                    HistoryMutation::Append => {
                        ensure!(
                            bindings.is_empty() && !messages.is_empty(),
                            "history append requires messages and no bindings"
                        );
                        self.ids.append(&messages)?;
                        self.history.extend(messages);
                    }
                    HistoryMutation::Checkpoint => {
                        self.root(pair)?;
                        ensure!(
                            bindings.iter().all(|binding| !self
                                .ids
                                .parts
                                .contains(&binding.part_id)
                                || self.capture.suffix.has_binding(binding)),
                            "checkpoint reuses an active result part"
                        );
                        let (suffix, history) = self.capture.suffix.rebase(
                            &self.history,
                            &messages,
                            &bindings,
                            false,
                        )?;
                        let mut ids = ActiveIds::default();
                        ids.append(&history)?;
                        self.ids = ids;
                        self.history = history;
                        self.capture = Capture {
                            owner: pair,
                            suffix,
                        };
                    }
                    HistoryMutation::Replace => bail!("history replacement is not admitted"),
                }
                self.revision = new_revision;
            }
            Payload::Tool {
                fact: ToolFactPayload::Settled { .. },
            } => {
                ensure!(
                    row.execution_id.is_none(),
                    "settlement carries an execution ID"
                );
                let execution = self.root(pair)?.execution;
                // Only the typed open identifies the root execution. The
                // settlement record must not manufacture an execution owner.
                let owner = Owner {
                    execution,
                    thread_turn: pair,
                };
                if let Some(effects) = self.pending.remove(&owner) {
                    for (id, effect) in effects {
                        self.resolved_call(&id, owner)?.completed = true;
                        self.capture_result(pair, &effect)?;
                    }
                }
                let (_, turn) = pair.context("settlement requires root attribution")?;
                self.turns
                    .get_mut(&turn)
                    .expect("checked root turn")
                    .settled = true;
                if self.capture.owner == pair {
                    self.capture = Capture::default();
                }
            }
            Payload::Tool { fact } => {
                ensure!(
                    row.thread_id.is_some() == row.turn_id.is_some(),
                    "tool execution requires both thread and turn or neither"
                );
                let execution = row.execution_id.context("tool row needs execution ID")?;
                if let Some((thread, turn)) = pair {
                    let begun = self
                        .turns
                        .get(&turn)
                        .context("tool row before typed turn open")?;
                    ensure!(
                        begun.execution == execution && (!begun.settled || begun.thread != thread),
                        "tool row uses a foreign execution or settled root"
                    );
                } else {
                    ensure!(
                        !self.executions.contains(&execution),
                        "turn-bound execution cannot emit detached tool facts"
                    );
                    self.detached.insert(execution);
                }
                self.tool(
                    Owner {
                        execution,
                        thread_turn: pair,
                    },
                    fact,
                )?;
            }
            // These kinds only affect areas outside this history projection.
            // All kinds that directly affect history need a typed transition.
            Payload::Deferred { source_kind } => match source_kind.as_str() {
                "context_request_recorded"
                | "context_response_recorded"
                | "model_request_recorded"
                | "model_message_recorded"
                | "model_response_recorded"
                | "hook_invoked" => {}
                _ => bail!("unsupported deferred row: {source_kind}"),
            },
        }
        self.rows = row.session_seq;
        Ok(())
    }

    fn root(&self, pair: Option<ThreadTurn>) -> Result<&Turn> {
        let (thread, turn) = pair.context("expected root thread and turn")?;
        let begun = self.turns.get(&turn).context("missing typed turn open")?;
        ensure!(
            thread == begun.thread && !begun.settled,
            "foreign or already settled root"
        );
        Ok(begun)
    }

    fn tool(&mut self, owner: Owner, fact: ToolFactPayload) -> Result<()> {
        match fact {
            ToolFactPayload::Requested {
                call,
                owner: requested_by,
            } => {
                if matches!(requested_by, OperationOwner::Workflow)
                    && owner.thread_turn == self.capture.owner
                {
                    self.capture.suffix.validate_call(&call)?;
                }
                ensure!(
                    self.calls
                        .insert(
                            call.id,
                            Call {
                                owner,
                                approval: None,
                                resolved: false,
                                completed: false,
                            }
                        )
                        .is_none(),
                    "tool requested more than once"
                );
            }
            ToolFactPayload::ApprovalRequested { call, .. } => {
                let state = self.call(&call.id, owner)?;
                ensure!(
                    !state.resolved && state.approval.is_none(),
                    "duplicate or late tool approval"
                );
                state.approval = Some(call);
            }
            ToolFactPayload::Resolved { call, resolution } => {
                let state = self.call(&call.id, owner)?;
                ensure!(
                    !state.resolved
                        && resolution.requested_approval() == state.approval.is_some()
                        // A deferred BeforeTool rewrite can precede approval;
                        // once approved, the actual recorded call is fixed.
                        && state.approval.as_ref().is_none_or(|approved| approved == &call),
                    "invalid tool resolution"
                );
                state.resolved = true;
            }
            ToolFactPayload::Effect { result } => {
                self.resolved_call(&result.call_id, owner)?;
                ensure!(
                    self.pending
                        .entry(owner)
                        .or_default()
                        .insert(result.call_id.clone(), result)
                        .is_none(),
                    "duplicate raw tool effect"
                );
            }
            ToolFactPayload::PresentedResult { result } => {
                self.resolved_call(&result.call_id, owner)?.completed = true;
                if let Some(effects) = self.pending.get_mut(&owner) {
                    if let Some(actual) = effects.remove(&result.call_id) {
                        ensure!(
                            actual.ok == result.ok
                                && actual.error == result.error
                                && actual.content == result.content,
                            "presented tool result changed recorded status, error or content"
                        );
                    }
                    if effects.is_empty() {
                        self.pending.remove(&owner);
                    }
                }
                self.capture_result(owner.thread_turn, &result)?;
            }
            ToolFactPayload::HistoryBindings { .. } | ToolFactPayload::Settled { .. } => {
                bail!("tool fact is in the wrong ordered row")
            }
        }
        Ok(())
    }

    fn call(&mut self, id: &str, owner: Owner) -> Result<&mut Call> {
        let state = self
            .calls
            .get_mut(id)
            .context("missing requested tool call")?;
        ensure!(state.owner == owner, "tool lifecycle attribution mismatch");
        Ok(state)
    }

    fn resolved_call(&mut self, id: &str, owner: Owner) -> Result<&mut Call> {
        let state = self.call(id, owner)?;
        ensure!(
            state.resolved && !state.completed,
            "tool call not active or not resolved"
        );
        Ok(state)
    }

    fn capture_result(&mut self, pair: Option<ThreadTurn>, result: &ToolResult) -> Result<()> {
        if self.capture.owner == pair
            && let Some(index) = self.capture.suffix.record_at(&mut self.history, result)?
        {
            self.ids.append(&self.history[index..index + 1])?;
            self.revision = self.revision.saturating_add(1);
        }
        Ok(())
    }
}
