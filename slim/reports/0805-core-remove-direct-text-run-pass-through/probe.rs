// The measured entry, reservation chain, completion, DTO and token code are
// copied verbatim from Core. External owners below are deterministic fixtures.
#![allow(dead_code)]
mod cancellation;
mod contracts {
    pub use super::cancellation::CancellationToken;
}
mod core {
    #[derive(Debug, Clone, Copy, PartialEq, Eq)]
    pub enum TurnSettlementStatus {
        Canceled,
        Timeout,
        Error,
    }
}
mod domain {
    mod image;
    mod run_options;
    pub use image::{ImageAttachment, UserMessageInput};
    pub use run_options::RunOptions;
    use serde::{Deserialize, Serialize};

    include!("permission-dto.rs");
    #[derive(Debug, PartialEq, Eq, Serialize)]
    pub struct AgentOutput {
        pub turn: usize,
        pub text: String,
    }
}

use anyhow::{Context, Result};
use cancellation::CancellationToken;
use domain::{AgentOutput, ImageAttachment, RunOptions, UserMessageInput};
use std::error::Error as StdError;
use std::fmt;
use std::io::{self, Write};
use std::sync::{
    Arc, Mutex as TraceMutex,
    atomic::{AtomicUsize, Ordering},
};
use tokio::sync::{Mutex, Notify, OwnedMutexGuard};
use tokio::time::{Duration, timeout};

type Trace = Arc<TraceMutex<Vec<String>>>;
fn record(trace: &Trace, text: impl Into<String>) {
    trace.lock().unwrap().push(text.into());
}

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
enum Mode {
    Normal,
    ReserveError,
    Queued,
    RecoverError,
    ModelError,
    Timeout,
    NotPersisted,
    SettleError,
    Followups,
    BeforeLockCancel,
    DuringTurnCancel,
    CancelAfterReply,
    AbortFuture,
}

struct Case {
    mode: Mode,
    trace: Trace,
    expected_text_ptr: usize,
    text: String,
    images: Vec<String>,
    wait: Notify,
}

struct ReservedUserMessage {
    turn_id: usize,
    intent: Option<String>,
    snapshot: Option<usize>,
    text: String,
}
enum UserMessageReservation {
    Start(ReservedUserMessage),
    Queued(()),
}
enum RootTurnSettlement {
    Complete(OwnedMutexGuard<()>),
    FollowUp(ReservedUserMessage),
}
struct Steering {
    case: Arc<Case>,
    gate: Arc<Mutex<()>>,
    returned_drafts: Arc<AtomicUsize>,
}
struct SteeringRunGuard {
    case: Arc<Case>,
    gate: Arc<Mutex<()>>,
    returned_drafts: Arc<AtomicUsize>,
}
impl Drop for SteeringRunGuard {
    fn drop(&mut self) {
        self.returned_drafts.fetch_add(1, Ordering::SeqCst);
        record(
            &self.case.trace,
            format!("guard:drop/gate-held={}", self.gate.try_lock().is_err()),
        );
    }
}
impl Steering {
    fn run_guard(&self) -> SteeringRunGuard {
        record(&self.case.trace, "guard:open");
        SteeringRunGuard {
            case: self.case.clone(),
            gate: self.gate.clone(),
            returned_drafts: self.returned_drafts.clone(),
        }
    }
    async fn lock_finalization(&self) -> OwnedMutexGuard<()> {
        let guard = self.gate.clone().lock_owned().await;
        record(&self.case.trace, "finalize:error-gate");
        guard
    }
    async fn settle_and_take_followup(&self, turn: usize) -> Result<RootTurnSettlement> {
        record(&self.case.trace, format!("settle:{turn}"));
        if self.case.mode == Mode::SettleError {
            anyhow::bail!("fixture settlement rejected");
        }
        if self.case.mode == Mode::Followups && turn < 3 {
            return Ok(RootTurnSettlement::FollowUp(ReservedUserMessage {
                turn_id: turn + 1,
                intent: Some("fixture wrong followup intent; replace from owner".into()),
                snapshot: Some(usize::MAX),
                text: format!("queued-{turn}"),
            }));
        }
        let guard = self.gate.clone().lock_owned().await;
        record(&self.case.trace, "finalize:complete-gate");
        Ok(RootTurnSettlement::Complete(guard))
    }
}
struct DisplayFixture {
    trace: Trace,
}
impl DisplayFixture {
    async fn begin_display_capture(&self) {
        record(&self.trace, "display:begin");
    }
}
struct SessionFixture {
    run_lock: Mutex<()>,
    steering: Steering,
    session_store: Option<DisplayFixture>,
}
impl SessionFixture {
    async fn release_history(&self) {
        let returned = self.steering.returned_drafts.load(Ordering::SeqCst);
        let held = self.steering.gate.try_lock().is_err();
        assert!(held);
        record(
            &self.steering.case.trace,
            format!("history:release/gate-held={held}/returned={returned}"),
        );
    }
}
struct AgentRuntime {
    session: SessionFixture,
    case: Arc<Case>,
}
impl AgentRuntime {
    fn fixture(mode: Mode, text: &str, input: &UserMessageInput) -> Arc<Self> {
        let case = Arc::new(Case {
            mode,
            trace: Arc::default(),
            expected_text_ptr: input.text.as_ptr() as usize,
            text: text.into(),
            images: input
                .images
                .iter()
                .map(|image| image.name.clone())
                .collect(),
            wait: Notify::new(),
        });
        let session = SessionFixture {
            run_lock: Mutex::new(()),
            steering: Steering {
                case: case.clone(),
                gate: Arc::new(Mutex::new(())),
                returned_drafts: Arc::new(AtomicUsize::new(0)),
            },
            session_store: Some(DisplayFixture {
                trace: case.trace.clone(),
            }),
        };
        Arc::new(Self { session, case })
    }
    async fn reserve_user_message_with_options(
        &self,
        input: UserMessageInput,
        opts: RunOptions,
    ) -> Result<UserMessageReservation> {
        assert!(self.session.run_lock.try_lock().is_err());
        assert_eq!(opts, RunOptions::default());
        assert_eq!(
            input.text.as_ptr() as usize,
            self.case.expected_text_ptr,
            "text must move intact"
        );
        assert_eq!(input.text, self.case.text);
        let images: Vec<_> = input.images.iter().map(|i| i.name.clone()).collect();
        assert_eq!(images, self.case.images);
        record(
            &self.case.trace,
            format!("admit:{:?}:{:?}", input.text, images),
        );
        match self.case.mode {
            Mode::ReserveError => {
                Err(anyhow::anyhow!("fixture admission error")).context("before reservation")
            }
            Mode::Queued => Ok(UserMessageReservation::Queued(())),
            _ => Ok(UserMessageReservation::Start(ReservedUserMessage {
                turn_id: 1,
                intent: Some("fixture original".into()),
                snapshot: Some(7),
                text: input.text,
            })),
        }
    }
    async fn validate_cached_resume(&self) -> Result<()> {
        record(&self.case.trace, "resume:verify");
        if self.case.mode == Mode::RecoverError {
            anyhow::bail!("fixture resume refused");
        }
        Ok(())
    }
    async fn run_one_turn(
        &self,
        reserved: ReservedUserMessage,
        cancellation: CancellationToken,
    ) -> Result<AgentOutput> {
        assert!(self.session.run_lock.try_lock().is_err());
        assert_eq!(reserved.intent.as_deref(), Some("fixture original"));
        assert_eq!(reserved.snapshot, Some(7));
        record(
            &self.case.trace,
            format!(
                "turn:{}:canceled={}",
                reserved.turn_id,
                cancellation.is_cancelled()
            ),
        );
        match self.case.mode {
            Mode::DuringTurnCancel | Mode::AbortFuture => {
                self.case.wait.notify_one();
                cancellation.cancelled().await;
                record(&self.case.trace, "token:observed");
            }
            Mode::CancelAfterReply => {
                record(&self.case.trace, "token:cancel inside a completed turn");
                cancellation.cancel();
            }
            Mode::ModelError => {
                return Err(anyhow::anyhow!("fixture model error")).context("projection failed");
            }
            Mode::Timeout => return Err(TurnAbort::WorkflowTimeout { timeout_ms: 15 }.into()),
            Mode::NotPersisted => {
                cancellation.cancel();
                return Err(TurnAbort::SettlementNotPersisted.into());
            }
            _ => (),
        }
        if cancellation.is_cancelled() && self.case.mode != Mode::CancelAfterReply {
            return Err(TurnAbort::Canceled.into());
        }
        Ok(AgentOutput {
            turn: reserved.turn_id,
            text: reserved.text,
        })
    }
}

mod entry {
    use super::{
        AgentOutput, AgentRuntime, CancellationToken, ReservedRunCompletion, ReservedUserMessage,
        Result, RootTurnSettlement, StdError, UserMessageReservation, fmt,
    };
    include!("turn-excerpt.rs");
}
use entry::TurnAbort;
include!("typed-entry.rs");
include!("completion.rs");

#[derive(Debug, Clone, Copy)]
enum Entry {
    FreshToken,
    SuppliedToken,
    Typed,
}

async fn dispatch(
    runtime: &AgentRuntime,
    input: UserMessageInput,
    token: CancellationToken,
    entry: Entry,
) -> Result<AgentOutput> {
    match entry {
        Entry::FreshToken => runtime.run(input.text).await,
        Entry::SuppliedToken => runtime.run_with_cancellation(input.text, token).await,
        Entry::Typed => runtime.run_input(input, token).await,
    }
}

fn error(result: &Result<AgentOutput>) -> String {
    match result {
        Ok(output) => serde_json::to_string(output).unwrap(),
        Err(error) => format!("{error:#}"),
    }
}
async fn case(mode: Mode, text: String, entry: Entry) -> (String, Vec<String>) {
    let images = if matches!(entry, Entry::Typed) {
        vec![ImageAttachment {
            name: "fixture-snow 雪".into(),
            mime_type: "image/png".into(),
            data: String::new(),
        }]
    } else {
        vec![]
    };
    let input = UserMessageInput { text, images };
    let runtime = AgentRuntime::fixture(mode, &input.text, &input);
    let token = CancellationToken::new();
    let lock = runtime.session.run_lock.lock().await;
    let mut first_poll = std::pin::pin!(dispatch(&runtime, input, token.clone(), entry));
    tokio::select! {
        biased;
        _ = &mut first_poll => panic!("started despite the run lock"),
        _ = std::future::ready(()) => (),
    };
    assert!(runtime.case.trace.lock().unwrap().is_empty());
    if mode == Mode::BeforeLockCancel {
        token.cancel();
        // Cancellation does not replace admission or release the lock owner.
        tokio::select! {
            biased;
            _ = &mut first_poll => panic!("cancel changed admission while the run lock is held"),
            _ = std::future::ready(()) => (),
        };
        assert!(runtime.case.trace.lock().unwrap().is_empty());
    }
    drop(lock);

    let result = if mode == Mode::DuringTurnCancel {
        let (result, ()) = tokio::join!(first_poll, async {
            runtime.case.wait.notified().await;
            token.cancel();
        });
        result
    } else {
        first_poll.await
    };
    let trace = runtime.case.trace.lock().unwrap().clone();
    let assert_last = |s| {
        assert_eq!(
            trace.last().map(String::as_str),
            Some(s),
            "{mode:?}: {trace:?}"
        )
    };
    assert!(runtime.session.run_lock.try_lock().is_ok());
    assert!(runtime.session.steering.gate.try_lock().is_ok());
    assert!(trace[0].starts_with("admit:"));
    match mode {
        Mode::Normal | Mode::Followups => {
            assert_eq!(
                result.as_ref().unwrap().turn,
                if mode == Mode::Normal { 1 } else { 3 }
            );
            assert_last("guard:drop/gate-held=true");
            assert!(
                trace
                    .iter()
                    .any(|x| x == "history:release/gate-held=true/returned=0")
            );
        }
        Mode::ReserveError | Mode::Queued => {
            assert!(result.is_err());
            assert_eq!(trace.len(), 1);
            if mode == Mode::Queued {
                assert_eq!(
                    error(&result),
                    "session acquired the run lock with an active root reservation"
                );
            }
        }
        Mode::BeforeLockCancel | Mode::DuringTurnCancel | Mode::CancelAfterReply => {
            assert_eq!(error(&result), "turn canceled by client");
            assert_last("history:release/gate-held=true/returned=1");
        }
        _ => {
            assert!(result.is_err());
            assert_last("guard:drop/gate-held=true");
            assert!(
                trace
                    .iter()
                    .any(|x| x == "history:release/gate-held=true/returned=0")
            );
            if mode == Mode::RecoverError {
                assert!(!trace.iter().any(|x| x.starts_with("turn:")));
            }
        }
    }
    assert!(!trace.iter().any(|x| x.starts_with("display:")));
    (error(&result), trace)
}

async fn drop_while_waiting() -> Vec<String> {
    let input = UserMessageInput::from("stop the local fixture");
    let runtime = AgentRuntime::fixture(Mode::AbortFuture, &input.text, &input);
    {
        let future = runtime.run_with_cancellation("not polled".into(), CancellationToken::new());
        drop(future);
        assert!(runtime.case.trace.lock().unwrap().is_empty());
    }
    let worker = runtime.clone();
    let running = tokio::spawn(async move {
        worker
            .run_with_cancellation(input.text, CancellationToken::new())
            .await
    });
    runtime.case.wait.notified().await;
    running.abort();
    assert!(running.await.unwrap_err().is_cancelled());
    assert!(runtime.session.run_lock.try_lock().is_ok());
    assert!(runtime.session.steering.gate.try_lock().is_ok());
    let trace = runtime.case.trace.lock().unwrap().clone();
    assert_eq!(
        trace.last().map(String::as_str),
        Some("guard:drop/gate-held=false")
    );
    assert!(!trace.iter().any(|x| x.starts_with("history:release")));
    trace
}

fn frame<T: serde::Serialize>(out: &mut impl Write, value: &T) {
    let bytes = serde_json::to_vec(value).unwrap();
    out.write_all(&(bytes.len() as u64).to_be_bytes()).unwrap();
    out.write_all(&bytes).unwrap();
}
fn main() {
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_time()
        .build()
        .unwrap();
    let (cases, aborts) = runtime.block_on(async {
        let mut cases = 0;
        let mut output = io::BufWriter::new(io::stdout().lock());
        for mode in [
            Mode::Normal,
            Mode::Queued,
            Mode::ReserveError,
            Mode::RecoverError,
            Mode::ModelError,
            Mode::Timeout,
            Mode::NotPersisted,
            Mode::SettleError,
            Mode::Followups,
            Mode::BeforeLockCancel,
            Mode::DuringTurnCancel,
            Mode::CancelAfterReply,
        ] {
            for entry in [Entry::FreshToken, Entry::SuppliedToken, Entry::Typed] {
                if matches!(entry, Entry::FreshToken)
                    && matches!(mode, Mode::BeforeLockCancel | Mode::DuringTurnCancel)
                {
                    continue;
                }
                for text in ["", " ", " local exercise ", "Строка\n雪\0🦀", "x y\r\t"] {
                    let (result, trace) =
                        timeout(Duration::from_secs(1), case(mode, text.into(), entry))
                            .await
                            .expect("fixture did not settle");
                    frame(&mut output, &(format!("{mode:?}/{entry:?}"), result, trace));
                    cases += 1;
                }
            }
        }
        for _ in 0..12 {
            let trace = timeout(Duration::from_secs(1), drop_while_waiting())
                .await
                .expect("fixture did not drop");
            frame(&mut output, &trace);
        }
        output.flush().unwrap();
        (cases, 12)
    });
    eprintln!("entry_cases={cases} abort_repeats={aborts}");
}
