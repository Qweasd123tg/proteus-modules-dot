//! Run both exact CLI formatting functions on typed, synthetic reports.
use proteus_contracts::{domain::ModelRef, model_standard::TokenUsage};
use proteus_core::core::{
    PROMPT_REPLAY_REPORT_SCHEMA_VERSION, PromptReplayCounts, PromptReplayNames,
    PromptReplayOutcomeStatus, PromptReplayOutcomeSummary, PromptReplayReport, PromptReplaySource,
    PromptReplayUsage,
};
use std::path::PathBuf;

mod new;
mod old;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

struct Counting;
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);

fn record(bytes: usize, released: usize) {
    CALLS.fetch_add(1, Relaxed);
    BYTES.fetch_add(bytes, Relaxed);
    let current = LIVE
        .fetch_update(Relaxed, Relaxed, |live| Some(live - released + bytes))
        .unwrap()
        - released
        + bytes;
    PEAK.fetch_max(current, Relaxed);
}

unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let pointer = unsafe { System.alloc(layout) };
        if !pointer.is_null() {
            record(layout.size(), 0);
        }
        pointer
    }

    unsafe fn dealloc(&self, pointer: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(pointer, layout) };
    }

    unsafe fn realloc(&self, pointer: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let pointer = unsafe { System.realloc(pointer, layout, size) };
        if !pointer.is_null() {
            record(size, layout.size());
        }
        pointer
    }
}

#[global_allocator]
static ALLOC: Counting = Counting;

fn report() -> PromptReplayReport {
    PromptReplayReport {
        schema_version: PROMPT_REPLAY_REPORT_SCHEMA_VERSION,
        source: PromptReplaySource {
            journal_path: PathBuf::from("/tmp/synthetic путь/journal.jsonl"),
            session_id: Default::default(),
            execution_id: proteus_contracts::domain::new_execution_id(),
            exchange_id: Default::default(),
            thread_id: None,
            turn_id: None,
        },
        recorded_model: ModelRef::new("mock", "retained"),
        replay_model: ModelRef::new("mock", "comparison"),
        replay_adapter: "synthetic".into(),
        recorded_outcome: PromptReplayOutcomeSummary {
            status: PromptReplayOutcomeStatus::Response,
            finish_reason: Some("stop".into()),
            error: None,
            text: Some("ignored here".into()),
        },
        replay_outcome: PromptReplayOutcomeSummary {
            status: PromptReplayOutcomeStatus::Response,
            finish_reason: Some("stop".into()),
            error: None,
            text: None,
        },
        text_equal: None,
        usage: PromptReplayUsage {
            recorded: Some(TokenUsage::new(19, 42)),
            replay: None,
        },
        local_tool_calls: PromptReplayCounts {
            recorded: 0,
            replay: 0,
        },
        local_tool_call_names: PromptReplayNames {
            recorded: vec![],
            replay: vec![],
        },
        hosted_activities: PromptReplayCounts {
            recorded: 0,
            replay: 0,
        },
        citations: PromptReplayCounts {
            recorded: 0,
            replay: 0,
        },
        request_hosted_tools: vec![],
        hosted_tools_allowed: false,
        duration_ms: 221,
    }
}

fn compare_values() {
    let mut cases = 0;
    for flag in [false, true] {
        for thread in [None, Some(Default::default())] {
            for turn in [None, Some(Default::default())] {
                for text in [None, Some(""), Some(" "), Some(" α 🦀\r\n\0β\\")] {
                    for text_equal in [None, Some(false), Some(true)] {
                        for names in [false, true] {
                            let mut report = report();
                            report.source.thread_id = thread;
                            report.source.turn_id = turn;
                            report.replay_outcome.text = text.map(str::to_owned);
                            report.hosted_tools_allowed = flag;
                            report.text_equal = text_equal;
                            if flag {
                                report.replay_outcome.status = PromptReplayOutcomeStatus::Error;
                                report.replay_outcome.error = Some("same\r\ninvalid text".into());
                                report.recorded_outcome.finish_reason = None;
                            }
                            if names {
                                report.request_hosted_tools =
                                    vec!["first".into(), "".into(), " β ".into()];
                                report.local_tool_call_names.recorded = vec!["".into()];
                                report.local_tool_call_names.replay =
                                    vec!["token, embedded".into(), "b".into()];
                            }
                            assert_eq!(
                                old::render_human_report(&report),
                                new::render_human_report(&report)
                            );
                            cases += 1;
                        }
                    }
                }
            }
        }
    }
    println!("exact human output cases: {cases}");
}

fn measure(
    report: &PromptReplayReport,
    label: &str,
    expected: &str,
    render: impl FnOnce(&PromptReplayReport) -> String,
) {
    let floor = LIVE.load(Relaxed);
    PEAK.store(floor, Relaxed);
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    let output = black_box(render(report));
    assert_eq!(output, expected);
    let calls = CALLS.load(Relaxed);
    let bytes = BYTES.load(Relaxed);
    let extra = PEAK.load(Relaxed) - floor;
    println!(
        "text={:7} output={:7} {label} calls={calls:3} requested={bytes:8} extra_live_peak={extra:8}",
        report.replay_outcome.text.as_ref().map_or(0, String::len),
        output.len()
    );
}

fn main() {
    compare_values();
    let mut report = report();
    for repeat in [0, 1, 50, 64_000] {
        report.replay_outcome.text = Some(" 🦀\r\nответ Ж\0".repeat(repeat));
        let expected = old::render_human_report(&report);
        measure(&report, "old", &expected, old::render_human_report);
        measure(&report, "new", &expected, new::render_human_report);
    }
}
