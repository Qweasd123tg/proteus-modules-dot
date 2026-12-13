use super::*;
use crate::{
    contracts::{
        CancellationToken, HookEvent, HookHandler, HookInput, HookResponse,
        WorkflowHistoryCheckpoint, WorkflowHistoryUpdate, WorkflowInvocationContext,
    },
    core::JournalEntry,
    domain::{Event, EventEnvelope},
};
use std::io::Write;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Mode {
    Direct,
    DirectCancel,
    Accept(u32),
    Overflow,
    Reject,
    BrokenWorkflow,
    CancelBeforeReview,
    CancelDuringReview,
    TimeoutDuringReview,
    DiscardPrepared,
    KeepPrepared,
}

struct Exercise {
    mode: Mode,
    trace: std::sync::Mutex<Vec<String>>,
    entered: tokio::sync::Notify,
}
impl Exercise {
    fn log(&self, line: String) {
        self.trace.lock().unwrap().push(line);
    }
}

#[async_trait]
impl EventSink for Exercise {
    async fn append(&self, envelope: EventEnvelope) -> Result<()> {
        if let Event::TurnFinished { output } = envelope.event {
            self.log(format!("final:{}", output.text));
        }
        Ok(())
    }
}

#[async_trait]
impl HookHandler for Exercise {
    async fn invoke(
        &self,
        input: HookInput,
        _: Arc<dyn crate::contracts::HookHost>,
    ) -> Result<HookResponse> {
        if let HookEvent::BeforeStop {
            history,
            attempt,
            output,
            ..
        } = input.event
        {
            assert_eq!(message_text_for_test(&history[0]), "question");
            assert_eq!(history.len(), attempt as usize + 2);
            assert_eq!(output.text, format!("candidate-{attempt}"));
            self.log(format!("review:{attempt}:{}", history.len()));
            match self.mode {
                Mode::Accept(n) if n > attempt => {
                    return Ok(HookResponse::ContinueTurn {
                        reason: "again".into(),
                    });
                }
                Mode::Overflow => {
                    return Ok(HookResponse::ContinueTurn {
                        reason: "again".into(),
                    });
                }
                Mode::Reject => anyhow::bail!("review declined"),
                Mode::CancelDuringReview | Mode::TimeoutDuringReview => {
                    self.entered.notify_one();
                    return std::future::pending().await;
                }
                _ => {}
            }
        }
        Ok(HookResponse::Continue)
    }
}

#[async_trait]
impl Workflow for Exercise {
    async fn run(
        &self,
        task: AgentTask,
        history: Vec<CanonicalMessage>,
        ctx: WorkflowInvocationContext,
    ) -> Result<WorkflowOutput> {
        assert_eq!(task.text, "question");
        let ctx = ctx.into_agent()?;
        let mut messages = Vec::new();
        let mut n = 0u32;
        if let Some(c) = &ctx.continuation {
            n = c.attempt;
            assert_eq!(c.current_user_message_id, history[0].id);
            assert_eq!(c.reason, "again");
            assert_eq!(c.history.new_messages, history[1..]);
            assert_eq!(history.len(), n as usize + 1);
            messages = c.history.new_messages.clone();
        }
        self.log(format!("workflow:{n}:{}", history.len()));
        if self.mode == Mode::BrokenWorkflow {
            anyhow::bail!("no candidate");
        }
        let mut reports = Vec::new();
        let mut replacement = None;
        if matches!(self.mode, Mode::DiscardPrepared | Mode::KeepPrepared) {
            let mut report =
                HistoryCompactionReport::unchanged(history.len(), Some("review-probe".into()));
            report.changed = true;
            report.output_messages = history.len();
            ctx.history_recorder
                .checkpoint(WorkflowHistoryCheckpoint {
                    history: WorkflowHistoryUpdate {
                        new_messages: vec![],
                        history_replacement: Some(history.clone()),
                        compactions: vec![report.clone()],
                    },
                    tool_results: vec![],
                    preparation_target: None,
                })
                .await?;
            self.log("prepared".into());
            if self.mode == Mode::KeepPrepared {
                reports = vec![report];
                replacement = Some(history.clone());
            }
        }
        let text = format!("candidate-{n}");
        messages.push(CanonicalMessage::text(MessageRole::Assistant, text.clone()));
        ctx.emit(Event::TurnFinished {
            output: AgentOutput::text(format!("raw-{n}")),
        })
        .await?;
        if matches!(self.mode, Mode::DirectCancel | Mode::CancelBeforeReview) {
            ctx.execution.scope.cancellation.cancel();
        }
        let mut output = WorkflowOutput::new(AgentOutput::text(text), messages);
        output.compactions = reports;
        output.history_replacement = replacement;
        Ok(output)
    }
}

async fn probe(
    persist: bool,
    mode: Mode,
    out: &mut std::fs::File,
    sizes: &mut std::fs::File,
) -> Result<()> {
    let dir = tempfile::tempdir()?;
    let config_path = dir.path().join("config.toml");
    let exercise = Arc::new(Exercise {
        mode,
        trace: Default::default(),
        entered: Default::default(),
    });
    let mut config = AppConfig::default();
    config.runtime.workflow_timeout_ms = if mode == Mode::TimeoutDuringReview {
        500
    } else {
        0
    };
    let runtime = Arc::new(
        AgentRuntime::builder(config, dir.path().into())
            .with_module_catalog(test_catalog())
            .with_session_storage(crate::test_support::storage(std::path::Path::new(".")))
            .with_event_sink(exercise.clone())
            .with_config_path(persist.then_some(config_path.as_path()))
            .build()?,
    );
    {
        let mut state = runtime.services.execution_state.write().await;
        let reg = state.registry_mut();
        reg.workflow = exercise.clone();
        reg.hooks = if matches!(mode, Mode::Direct | Mode::DirectCancel) {
            vec![]
        } else {
            vec![("review-probe".into(), exercise.clone())]
        };
    }
    let cancel = CancellationToken::new();
    let run = runtime.run_with_cancellation("question".into(), cancel.clone());
    writeln!(sizes, "{persist} {mode:?} {}", std::mem::size_of_val(&run))?;
    tokio::pin!(run);
    if mode == Mode::CancelDuringReview {
        tokio::select! {
            result=&mut run => panic!("review not reached: {result:?}"),
            _=exercise.entered.notified()=>{}
        }
        let UserMessageReservation::Queued(_) = runtime
            .reserve_user_message("not yet delivered".into())
            .await?
        else {
            panic!("expected pending input")
        };
        cancel.cancel();
    }
    let result = tokio::time::timeout(Duration::from_secs(6), &mut run).await?;
    let status = match &result {
        Ok(o) => format!("ok:{}", o.text),
        Err(e) => format!("{e:#}"),
    };
    let history = runtime.history().await?;
    let rows = history
        .iter()
        .map(message_text_for_test)
        .collect::<Vec<_>>();
    let queue = runtime.session.steering.subscribe_queue().borrow().clone();
    let retained = queue
        .retained
        .iter()
        .map(|(_, s, _)| s.as_str())
        .collect::<Vec<_>>();
    let trace = exercise.trace.lock().unwrap().clone();
    let mut journal = Vec::new();
    if let Some(store) = &runtime.session.session_store {
        assert_eq!(store.load_messages()?, history);
        for record in store.load_records()? {
            match record.entry {
                JournalEntry::TurnSettled(settlement) => {
                    journal.push(format!("settled:{:?}", settlement.status))
                }
                JournalEntry::HookInvoked(hook)
                    if matches!(hook.input.event, HookEvent::BeforeStop { .. }) =>
                {
                    journal.push("review-attempt".into())
                }
                _ => {}
            }
        }
    }
    writeln!(
        out,
        "{persist} {mode:?} {status:?} {trace:?} {rows:?} {retained:?} {journal:?}"
    )?;
    let finals = trace.iter().filter(|s| s.starts_with("final:")).count();
    assert_eq!(rows[0], "question");
    assert!(!rows.iter().any(|s| s == "not yet delivered"));
    match mode {
        Mode::Direct => {
            assert!(result.is_ok());
            assert!(trace.contains(&"final:raw-0".into()));
            assert_eq!(finals, 1);
        }
        Mode::DirectCancel => {
            assert!(result.is_err());
            assert_eq!(rows.len(), 1);
        }
        Mode::Accept(n) => {
            assert_eq!(status, format!("ok:candidate-{n}"));
            assert_eq!(rows.len(), 2 + n as usize);
            assert_eq!(finals, 1);
            assert!(trace.contains(&format!("final:candidate-{n}")));
        }
        Mode::Overflow => {
            assert!(status.contains("continuation limit exceeded (8)"));
            assert_eq!(rows.len(), 10);
            assert_eq!(finals, 0);
        }
        Mode::KeepPrepared => {
            assert_eq!(status, "ok:candidate-0");
            assert!(trace.contains(&"prepared".into()));
            assert_eq!(finals, 1);
        }
        Mode::DiscardPrepared => {
            assert!(status.contains("discarded a committed context preparation"));
            assert!(trace.contains(&"prepared".into()));
            assert_eq!(finals, 0);
        }
        Mode::BrokenWorkflow => {
            assert!(status.contains("no candidate"));
            assert_eq!(rows.len(), 1);
            assert_eq!(finals, 0);
        }
        Mode::CancelDuringReview => {
            assert!(result.is_err());
            assert_eq!(retained, vec!["not yet delivered"]);
            assert_eq!(rows.len(), 2);
            assert_eq!(finals, 0);
        }
        Mode::TimeoutDuringReview => {
            assert!(status.contains("workflow timed out"));
            assert_eq!(rows.len(), 2);
            assert_eq!(finals, 0);
        }
        Mode::Reject | Mode::CancelBeforeReview => {
            assert!(result.is_err());
            assert_eq!(rows.len(), 2);
            assert_eq!(finals, 0);
        }
    }
    Ok(())
}

#[tokio::test]
async fn arch24_review_parity() -> Result<()> {
    let path = std::env::var("ARCH24_TRACE")?;
    let mut out = std::fs::File::create(&path)?;
    let mut sizes = std::fs::File::create(format!("{path}.sizes"))?;
    for persist in [false, true] {
        for mode in [
            Mode::Direct,
            Mode::DirectCancel,
            Mode::Accept(0),
            Mode::Accept(1),
            Mode::Accept(2),
            Mode::Accept(7),
            Mode::Accept(8),
            Mode::Overflow,
            Mode::Reject,
            Mode::BrokenWorkflow,
            Mode::CancelBeforeReview,
            Mode::CancelDuringReview,
            Mode::TimeoutDuringReview,
            Mode::DiscardPrepared,
            Mode::KeepPrepared,
        ] {
            probe(persist, mode, &mut out, &mut sizes).await?;
        }
    }
    Ok(())
}
