use proteus_contracts::domain::{ToolContent, ToolResult};
use serde_json::json;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};

struct Allocator;
#[global_allocator]
static ALLOCATOR: Allocator = Allocator;
static TRACK: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static REQUESTED: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);

fn increase(size: usize) {
    PEAK.fetch_max(LIVE.fetch_add(size, Relaxed) + size, Relaxed);
}

unsafe impl GlobalAlloc for Allocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let out = unsafe { System.alloc(layout) };
        if TRACK.load(Relaxed) && !out.is_null() {
            CALLS.fetch_add(1, Relaxed);
            REQUESTED.fetch_add(layout.size(), Relaxed);
            increase(layout.size());
        }
        out
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        if TRACK.load(Relaxed) {
            LIVE.fetch_sub(layout.size(), Relaxed);
        }
        unsafe { System.dealloc(ptr, layout) }
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let out = unsafe { System.realloc(ptr, layout, size) };
        if TRACK.load(Relaxed) && !out.is_null() {
            CALLS.fetch_add(1, Relaxed);
            REQUESTED.fetch_add(size, Relaxed);
            LIVE.fetch_sub(layout.size(), Relaxed);
            increase(size);
        }
        out
    }
}

fn item(text: &str) -> ToolContent {
    ToolContent::Text { text: text.into() }
}
fn content(parts: Vec<ToolContent>) -> ToolResult {
    ToolResult::ok("fixture".into(), "").with_content(parts)
}
fn sample(name: &str, r: ToolResult) {
    let mut expected = Vec::new();
    r.write_text_or_status(&mut expected).unwrap();
    for x in [&CALLS, &REQUESTED, &LIVE, &PEAK] {
        x.store(0, Relaxed);
    }
    TRACK.store(true, Relaxed);
    let displayed = black_box(&r).text_or_status();
    TRACK.store(false, Relaxed);
    assert_eq!(expected, displayed.as_bytes());
    assert_eq!(LIVE.load(Relaxed), displayed.capacity());
    println!(
        "{name} {} {} {} {}",
        displayed.len(),
        CALLS.load(Relaxed),
        REQUESTED.load(Relaxed),
        PEAK.load(Relaxed)
    );
}
fn main() {
    println!("case bytes alloc_or_realloc requested_bytes extra_live_peak_bytes");
    sample("zero", content(vec![item(""), item("")]));
    sample("one_text", content(vec![item(""), item("café 界🦀"), item("")]));
    sample("one_json", content(vec![ToolContent::Json { value: json!({"x": ["é", 1, null]}) }]));
    sample("two_text", content(vec![item("café"), item(""), item("世界")]));
    sample("two_mixed", content(vec![item("text"), ToolContent::Json { value: json!({"enabled": true}) }]));
    sample("twelve", content((0..12).map(|i| item(&format!("page {i}"))).collect()));
    sample("large_one", content(vec![item(&"x".repeat(1024 * 1024))]));
    sample("direct", ToolResult::ok("fixture".into(), "direct value"));
}
