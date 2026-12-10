#![allow(dead_code)]
use proteus_contracts::{
    contracts::ContextPreparationInput,
    domain::{ContextChunk, ModelRef, ToolCall, ToolResult},
    model_standard::{
        CanonicalMessage, CanonicalModelRequest, CanonicalModelResponse, ContentPart, FinishReason,
        MessageRole,
    },
    process_module::{HookModuleHost, ProcessModuleError},
};
use serde_json::{Value, json};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    path::PathBuf,
    sync::atomic::{AtomicBool, AtomicIsize, AtomicUsize, Ordering::Relaxed},
};
#[path = "hook/codex-context-preparation/src/host_call.rs"]
mod host_call;
#[path = "hook/codex-context-preparation/src/message_text.rs"]
mod message_text;
#[path = "hook/codex-context-preparation/src/summary.rs"]
mod summary;
struct Watch;
#[global_allocator]
static ALLOCATOR: Watch = Watch;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static LIVE: AtomicIsize = AtomicIsize::new(0);
static PEAK: AtomicIsize = AtomicIsize::new(0);
fn record(delta: isize) {
    if ACTIVE.load(Relaxed) {
        let n = LIVE.fetch_add(delta, Relaxed) + delta;
        PEAK.fetch_max(n, Relaxed);
    }
}
unsafe impl GlobalAlloc for Watch {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(l) };
        if !p.is_null() {
            record(l.size() as isize)
        }
        p
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc_zeroed(l) };
        if !p.is_null() {
            record(l.size() as isize)
        }
        p
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        record(-(l.size() as isize));
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        let p = unsafe { System.realloc(p, l, n) };
        if !p.is_null() {
            record(n as isize - l.size() as isize)
        }
        p
    }
}
struct Replay<'a> {
    response: &'a str,
    cancel_on_check: Option<usize>,
    checks: AtomicUsize,
    calls: AtomicUsize,
    fail: bool,
}
impl HookModuleHost for Replay<'_> {
    fn is_cancelled(&self) -> Result<bool, ProcessModuleError> {
        let n = self.checks.fetch_add(1, Relaxed) + 1;
        Ok(self.cancel_on_check == Some(n))
    }
    fn complete_model_json(&self, request: String) -> Result<String, ProcessModuleError> {
        self.calls.fetch_add(1, Relaxed);
        assert!(request.contains("suppress_stream_deltas"));
        if self.fail {
            Err(ProcessModuleError::new("inert fixture failed"))
        } else {
            Ok(self.response.to_owned())
        }
    }
}
fn host(response: &str, cancel_on_check: Option<usize>, fail: bool) -> Replay<'_> {
    Replay {
        response,
        cancel_on_check,
        checks: AtomicUsize::new(0),
        calls: AtomicUsize::new(0),
        fail,
    }
}
fn response(messages: Vec<CanonicalMessage>, finish: FinishReason, tools: bool) -> String {
    let calls = if tools {
        vec![ToolCall::new("fixture", "no_execution", Value::Null)]
    } else {
        vec![]
    };
    serde_json::to_string(&CanonicalModelResponse::from_messages(
        messages, calls, finish,
    ))
    .unwrap()
}
fn text(role: MessageRole, t: &str) -> CanonicalMessage {
    CanonicalMessage::text(role, t)
}
fn invoke(input: &ContextPreparationInput, raw: &str, cancel: Option<usize>, fail: bool) -> Value {
    let mut h = host(raw, cancel, fail);
    let result = summary::try_model_summary(input, &[], &mut h);
    let details = match result {
        Ok(s) => json!({"output":s}),
        Err(e) => json!({"error":e.message,"model_failure":e.model_failure}),
    };
    json!({"result":details,"checks":h.checks.load(Relaxed),"calls":h.calls.load(Relaxed)})
}
fn main() {
    let input = ContextPreparationInput::new(
        vec![],
        Some(CanonicalModelRequest::new(
            ModelRef::new("fake", "fixture"),
            vec![],
        )),
    );
    let empty = ContextPreparationInput::new(vec![], None);
    let flavors = [
        vec![text(MessageRole::User, "only user")],
        vec![text(MessageRole::Assistant, "")],
        vec![text(MessageRole::Assistant, " \t\u{2003}\u{202F}\r\n")],
        vec![text(MessageRole::Assistant, "\0\u{2003}\tα\r\n  \u{3000}")],
        vec![
            text(MessageRole::Assistant, "previous"),
            text(MessageRole::Assistant, "current"),
            text(MessageRole::User, "not summary"),
        ],
        vec![CanonicalMessage::new(
            MessageRole::Assistant,
            vec![
                ContentPart::Text {
                    text: "\tfront".into(),
                },
                ContentPart::Reasoning {
                    text: "not visible".into(),
                    signature: None,
                },
                ContentPart::Text {
                    text: String::new(),
                },
                ContentPart::Context {
                    chunk: ContextChunk::new("fixture", "context 🦀"),
                },
                ContentPart::FileRef {
                    path: PathBuf::from("α"),
                    content: None,
                },
                ContentPart::ToolResult {
                    result: ToolResult::ok("fixture".to_owned(), "status"),
                },
                ContentPart::Opaque {
                    format: "fixture/opaque".into(),
                    data: Value::Null,
                },
                ContentPart::FileRef {
                    path: PathBuf::from("β"),
                    content: Some(" trailing\n".into()),
                },
            ],
        )],
    ];
    let mut results = vec![];
    for rows in flavors {
        for finish in [
            FinishReason::Stop,
            FinishReason::Length,
            FinishReason::ToolCalls,
            FinishReason::Unknown,
        ] {
            for tools in [true, false] {
                let raw = response(rows.clone(), finish.clone(), tools);
                for cancel in [None, Some(1), Some(2)] {
                    for fail in [true, false] {
                        results.push(invoke(&input, &raw, cancel, fail));
                    }
                }
            }
        }
    }
    for raw in ["", "{", "null", "0", "[]", "{}", r#"{"messages":0}"#] {
        results.push(invoke(&input, raw, None, false));
        results.push(invoke(&empty, raw, None, false));
        results.push(invoke(&input, raw, Some(2), false));
    }
    let result_file = std::env::args().nth(1).unwrap();
    std::fs::write(result_file, serde_json::to_vec(&results).unwrap()).unwrap();
    println!("{} response/cancellation fixtures", results.len());
    let source = "z".repeat(1_048_576);
    let raw = response(
        vec![text(MessageRole::Assistant, &source)],
        FinishReason::Stop,
        false,
    );
    let mut h = host(&raw, None, false);
    let _ = summary::try_model_summary(&input, &[], &mut h).unwrap();
    let mut h = host(&raw, None, false);
    LIVE.store(0, Relaxed);
    PEAK.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let output = std::hint::black_box(summary::try_model_summary(&input, &[], &mut h)).unwrap();
    ACTIVE.store(false, Relaxed);
    let live = LIVE.load(Relaxed);
    let prefix = message_text::SUMMARY_PREFIX;
    assert_eq!(
        output.strip_prefix(prefix).unwrap().strip_prefix('\n'),
        Some(source.as_str())
    );
    assert_eq!(live as usize, output.capacity());
    println!(
        "1-MiB fixture peak-live requested bytes: {}",
        PEAK.load(Relaxed)
    );
}
