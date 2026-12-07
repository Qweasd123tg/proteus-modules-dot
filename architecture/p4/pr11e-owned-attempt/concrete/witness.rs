//! Standalone concrete wiring witness for the exact two Core port modules;
//! no Core app runtime, listener, provider, workflow, or legacy storage actor.
mod migrated_text;
mod turn_terminal;

use std::{
    path::{Path, PathBuf},
    sync::{
        Arc, Mutex,
        atomic::{AtomicUsize, Ordering},
    },
};

use anyhow::{Context, Result, bail, ensure};
use async_trait::async_trait;
use migrated_text::{
    AttemptOwner, FactAck, MigratedTextAttempt, MigratedTextStore, OpenAck, TerminalAck,
};
use proteus_contracts::{
    contracts::{
        ContextBuildOutcome, ExecutionAttribution, ModelCallOrigin, OperationOwner,
        StorageRevision, WorkflowHistoryCheckpoint, WorkflowHistoryUpdate,
    },
    domain::{AgentOutput, AgentTask, ExecutionId, ModelRef, RecordId, SessionId},
    model_standard::{
        CanonicalMessage, CanonicalModelRequest, CanonicalModelResponse, FinishReason, MessageRole,
    },
    storage::journal::{
        ContextRequestRecorded, ContextResponseRecorded, JournalEntry, ModelMessageRecorded,
        ModelRequestRecorded, ModelResponseOutcome, ModelResponseRecorded, TurnOpened,
    },
};
use record_store::sqlite_conversation as sqlite;
use serde_json::{Value, json};
use turn_terminal::{TurnTerminalBinding, TurnTerminalHistory};
use uuid::Uuid;

const SESSION: Uuid = Uuid::from_u128(0xa3);
const EXECUTION: Uuid = Uuid::from_u128(0xa4);
const THREAD: Uuid = Uuid::from_u128(0xa5);
const TURN: Uuid = Uuid::from_u128(0xa6);
const PREDECESSOR: StorageRevision = StorageRevision {
    session_seq: 0,
    history_revision: 4,
};
const FINISHED: StorageRevision = StorageRevision {
    session_seq: 1,
    history_revision: 5,
};
const INPUT: &str = "synthetic legacy-style input";
const ASSISTANT: &str = "synthetic model reply";
const RESULT: &str = "typed terminal result";

fn binding() -> sqlite::ConversationBinding {
    sqlite::ConversationBinding {
        scope: Uuid::from_u128(0xa1),
        log_id: Uuid::from_u128(0xa2),
        session_id: SESSION,
        generation: Uuid::from_u128(0xa7),
        base_history_revision: PREDECESSOR.history_revision,
        base_seal_sha256: "a".repeat(64),
    }
}

fn attribution() -> ExecutionAttribution {
    ExecutionAttribution::for_turn(ExecutionId::from_uuid(EXECUTION), SESSION, THREAD, TURN)
}

fn to_boundary(value: StorageRevision) -> sqlite::Boundary {
    sqlite::Boundary {
        sequence: value.session_seq,
        history_revision: value.history_revision,
    }
}

fn from_boundary(value: sqlite::Boundary) -> StorageRevision {
    StorageRevision {
        session_seq: value.sequence,
        history_revision: value.history_revision,
    }
}

fn to_owner(value: AttemptOwner) -> sqlite::AttemptOwner {
    sqlite::AttemptOwner {
        opened_id: value.opened_id,
        execution_id: value.execution_id,
        terminal_operation_id: value.terminal_operation_id,
    }
}

fn from_owner(value: sqlite::AttemptOwner) -> AttemptOwner {
    AttemptOwner {
        opened_id: value.opened_id,
        execution_id: value.execution_id,
        terminal_operation_id: value.terminal_operation_id,
    }
}

struct SqlitePort {
    root: PathBuf,
    binding: sqlite::ConversationBinding,
    writer: Mutex<sqlite::SqliteConversationWriter>,
    opened: Mutex<Option<AttemptOwner>>,
    writes: AtomicUsize,
    readbacks: AtomicUsize,
}

#[async_trait]
impl MigratedTextStore for SqlitePort {
    fn session_id(&self) -> SessionId {
        self.binding.session_id
    }

    async fn open_attempt(
        &self,
        owner: AttemptOwner,
        predecessor: StorageRevision,
        payload: &[u8],
    ) -> Result<OpenAck> {
        match self.writer.lock().unwrap().open_attempt(
            to_owner(owner),
            to_boundary(predecessor),
            payload,
        )? {
            sqlite::OpenOutcome::Opened(receipt) => {
                ensure!(receipt.fact_count == 0, "fresh admission has prior facts");
                *self.opened.lock().unwrap() = Some(from_owner(receipt.owner));
                Ok(OpenAck::Opened {
                    owner: from_owner(receipt.owner),
                    predecessor: from_boundary(receipt.previous),
                })
            }
            sqlite::OpenOutcome::Existing(_) => Ok(OpenAck::Existing),
        }
    }

    async fn append_fact(
        &self,
        owner: AttemptOwner,
        fact: RecordId,
        expected_fact_count: u64,
        payload: &[u8],
    ) -> Result<FactAck> {
        let receipt = self.writer.lock().unwrap().append_attempt_fact(
            to_owner(owner),
            fact,
            expected_fact_count,
            payload,
        )?;
        Ok(FactAck {
            owner: from_owner(receipt.owner),
            fact: receipt.fact_id,
            count: receipt.fact_count,
        })
    }

    async fn finish_attempt(
        &self,
        owner: AttemptOwner,
        expected_fact_count: u64,
        predecessor: StorageRevision,
        history_revision: u64,
        payload: &[u8],
    ) -> Result<TerminalAck> {
        ensure!(
            self.writes.fetch_add(1, Ordering::SeqCst) == 0,
            "fixture must not execute a second terminal write"
        );
        let committed = self.writer.lock().unwrap().finish_attempt(
            to_owner(owner),
            expected_fact_count,
            sqlite::TurnAppend {
                operation_id: owner.terminal_operation_id,
                expected: to_boundary(predecessor),
                history_revision,
                body: payload,
            },
        )?;
        ensure!(
            from_boundary(committed.current) == FINISHED,
            "physical commit revision"
        );
        // Lose only the response after SQLite has acknowledged actual commit.
        bail!("synthetic transport lost terminal response after real commit")
    }

    async fn read_terminal(&self, owner: AttemptOwner) -> Result<Option<TerminalAck>> {
        self.readbacks.fetch_add(1, Ordering::SeqCst);
        selected_terminal(&self.root, &self.binding, to_owner(owner))
    }
}

fn selected_terminal(
    root: &Path,
    binding: &sqlite::ConversationBinding,
    owner: sqlite::AttemptOwner,
) -> Result<Option<TerminalAck>> {
    let Some(attempt) = sqlite::read_conversation_attempt(root, binding, owner.opened_id)? else {
        return Ok(None);
    };
    let sqlite::AttemptStatus::Terminal { open, receipt } = attempt.status else {
        return Ok(None);
    };
    ensure!(open.owner == owner, "foreign terminal owner");
    let (cold, payload) =
        sqlite::read_conversation_turn(root, binding, owner.terminal_operation_id)?
            .context("reserved terminal absent")?;
    ensure!(receipt == cold, "attempt status differs from terminal row");
    Ok(Some(TerminalAck {
        owner: from_owner(open.owner),
        predecessor: from_boundary(cold.previous),
        revision: from_boundary(cold.current),
        payload,
    }))
}

fn read(root: &Path, opened_id: Uuid) -> Result<Value> {
    let binding = binding();
    let attempt = sqlite::read_conversation_attempt(root, &binding, opened_id)?
        .context("opening not found")?;
    let sqlite::AttemptStatus::Terminal { open, receipt } = attempt.status else {
        bail!("attempt is unconfirmed; cannot recover successful output");
    };
    ensure!(
        open.owner.opened_id == opened_id
            && open.owner.execution_id == EXECUTION
            && from_boundary(open.previous) == PREDECESSOR
            && open.fact_count == 6,
        "cold owner/fact count mismatch"
    );
    let opening: Value = serde_json::from_slice(&attempt.opened_body)?;
    ensure!(
        opening["version"] == 1 && opening["opened"]["kind"] == "turn_opened",
        "missing original durable opening"
    );
    ensure!(
        !String::from_utf8(attempt.opened_body)?.contains("ORIGINAL-SECRET"),
        "original opening secret stored"
    );
    let typed: TurnTerminalBinding = serde_json::from_value(opening["binding"].clone())?;
    ensure!(
        typed.attribution == attribution()
            && typed.opened_record_id == opened_id
            && typed.operation_id == open.owner.terminal_operation_id,
        "opening typed/physical owner mismatch"
    );
    let mut fact_kinds = Vec::new();
    for (i, fact) in attempt.facts.iter().enumerate() {
        ensure!(
            fact.receipt.owner == open.owner && fact.receipt.fact_count == i as u64 + 1,
            "cold fact owner/order mismatch"
        );
        let row: Value = serde_json::from_slice(&fact.body)?;
        let kind = if row["kind"] == "journal" {
            row["entry"]["kind"].clone()
        } else {
            row["kind"].clone()
        };
        fact_kinds.push(kind);
    }
    ensure!(
        fact_kinds
            == [
                "context_request_recorded",
                "context_response_recorded",
                "model_request_recorded",
                "model_message_recorded",
                "model_response_recorded",
                "checkpoint",
            ],
        "cold fact kinds do not match the recorded order"
    );
    let terminal =
        selected_terminal(root, &binding, open.owner)?.context("terminal read closure missing")?;
    let recovered = turn_terminal::recover(
        typed,
        PREDECESSOR,
        receipt.operation_id,
        receipt.current.sequence,
        &terminal.payload,
    )?;
    ensure!(
        recovered.revision == FINISHED && recovered.output.text == RESULT,
        "wrong typed terminal output"
    );
    let TurnTerminalHistory::Append { messages } = recovered.history else {
        bail!("expected canonical append from successful typed terminal");
    };
    ensure!(
        messages.len() == 2
            && messages[0].role == MessageRole::User
            && messages[1].role == MessageRole::Assistant
            && messages[0].display_text() == INPUT
            && messages[1].display_text() == ASSISTANT,
        "wrong recovered canonical history"
    );
    Ok(json!({
        "session_id":binding.session_id,"opened_id":opened_id,"terminal_operation_id":receipt.operation_id,
        "predecessor":PREDECESSOR,"revision":recovered.revision,"history_messages":messages.len(),
        "fact_kinds":fact_kinds,"typed_output":recovered.output,"record_sha256":receipt.record_sha256,
        "body_sha256":recovered.body_sha256,"dispatches":0
    }))
}

async fn write(root: &Path) -> Result<Value> {
    let binding = binding();
    let port = Arc::new(SqlitePort {
        root: root.into(),
        writer: Mutex::new(sqlite::SqliteConversationWriter::create(root, &binding)?),
        binding,
        opened: Mutex::new(None),
        writes: AtomicUsize::new(0),
        readbacks: AtomicUsize::new(0),
    });
    let attr = attribution();
    let input = CanonicalMessage::text(MessageRole::User, INPUT);
    let assistant = CanonicalMessage::text(MessageRole::Assistant, ASSISTANT);
    let task = AgentTask::new(INPUT, "/fixture".into());
    let opened = TurnOpened {
        task: task.clone(),
        intent: None,
        base_history_revision: PREDECESSOR.history_revision,
        module_epoch: 0,
        config_snapshot: json!({"secret":"ORIGINAL-SECRET"}),
    };
    let live = MigratedTextAttempt::open(port.clone(), attr, PREDECESSOR, opened, &input).await?;
    let ctx = Uuid::from_u128(0xa8);
    let model = Uuid::from_u128(0xa9);
    live.record(
        attr,
        JournalEntry::ContextRequestRecorded(ContextRequestRecorded {
            invocation_id: ctx,
            task,
        }),
    )
    .await?;
    live.record(
        attr,
        JournalEntry::ContextResponseRecorded(ContextResponseRecorded {
            invocation_id: ctx,
            outcome: ContextBuildOutcome::Success {
                bundle: proteus_contracts::domain::ContextBundle::new(vec![]),
            },
        }),
    )
    .await?;
    live.record(
        attr,
        JournalEntry::ModelRequestRecorded(ModelRequestRecorded {
            exchange_id: model,
            origin: ModelCallOrigin::Direct,
            owner: OperationOwner::Workflow,
            request: CanonicalModelRequest::new(
                ModelRef::new("fixture", "not-spawned"),
                vec![input.clone()],
            ),
        }),
    )
    .await?;
    live.record(
        attr,
        JournalEntry::ModelMessageRecorded(ModelMessageRecorded {
            exchange_id: model,
            message: assistant.clone(),
        }),
    )
    .await?;
    live.record(
        attr,
        JournalEntry::ModelResponseRecorded(ModelResponseRecorded {
            exchange_id: model,
            outcome: ModelResponseOutcome::Response {
                response: CanonicalModelResponse::from_messages(
                    vec![assistant.clone()],
                    vec![],
                    FinishReason::Stop,
                ),
            },
        }),
    )
    .await?;
    live.checkpoint(&WorkflowHistoryCheckpoint {
        history: WorkflowHistoryUpdate {
            new_messages: vec![assistant.clone()],
            history_replacement: None,
            compactions: vec![],
        },
        tool_results: vec![],
        preparation_target: None,
    })
    .await?;
    ensure!(
        live.finish(vec![input, assistant], AgentOutput::text(RESULT))
            .await?
            == FINISHED,
        "Core could not confirm the physical terminal after ACK loss"
    );
    ensure!(
        live.finish(vec![], AgentOutput::text("must not write"))
            .await
            .is_err(),
        "double finish"
    );
    let opened = port
        .opened
        .lock()
        .unwrap()
        .context("missing opening owner")?;
    ensure!(
        port.writes.load(Ordering::SeqCst) == 1 && port.readbacks.load(Ordering::SeqCst) == 1,
        "unexpected retry or readback"
    );
    drop(live);
    drop(port);
    let mut summary = read(root, opened.opened_id)?;
    summary["terminal_write_attempts"] = 1.into();
    summary["lost_ack_recoveries"] = 1.into();
    Ok(summary)
}

fn main() -> Result<()> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    let report = match args.as_slice() {
        [mode, root] if mode == "write" => tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()?
            .block_on(write(Path::new(root)))?,
        [mode, root, opened] if mode == "read" => read(Path::new(root), Uuid::parse_str(opened)?)?,
        _ => bail!("usage: write PRIVATE_FIXTURE_ROOT | read PRIVATE_FIXTURE_ROOT OPEN_UUID"),
    };
    println!("{report}");
    Ok(())
}
