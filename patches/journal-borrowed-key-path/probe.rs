// Source files are loaded verbatim. This fixture calls Value-based redaction only.
use serde_json::{Value, json};
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};

mod model_standard {
    pub type CanonicalMessage = serde_json::Value;
}
#[allow(dead_code)]
mod before {
    include!(env!("BASELINE_REDACTION"));
}
#[allow(dead_code)]
mod after {
    include!(env!("CANDIDATE_REDACTION"));
}

struct Counter;
static RECORD: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
fn record(size: usize) {
    if RECORD.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(size, Relaxed);
    }
}
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record(size);
        unsafe { System.realloc(ptr, layout, size) }
    }
}
#[global_allocator]
static ALLOC: Counter = Counter;

fn apply(mut value: Value, redact: fn(&mut Value) -> bool) -> (Value, bool, usize, usize) {
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    RECORD.store(true, Relaxed);
    let changed = redact(&mut value);
    RECORD.store(false, Relaxed);
    (value, changed, CALLS.load(Relaxed), BYTES.load(Relaxed))
}

fn node(value: Value) -> Value {
    json!({
        "request": {
            "tools": [{"input_schema": value.clone(), "surface": {"output_schema": value.clone()},
                       "metadata": value.clone()}],
            "response_format": {"JsonSchema": {"schema": value.clone()}}
        },
        "config_snapshot": {"tools": [{"spec": {"input_schema": value.clone(), "surface": {"output_schema": value.clone()}}}]},
        "spec": {"input_schema": value.clone(), "surface": {"output_schema": value.clone()}},
        "items": [{"metadata": value.clone(), "long_normal_description": "synthetic"}],
        "unrelated": value
    })
}

fn main() {
    let valid = ["authorization", "api_key", "access_token", "refresh_token",
                 "session_token", "password", "secret", "cookie", "set_cookie"];
    let mut aliases = serde_json::Map::new();
    for expected in valid {
        let bytes = expected.as_bytes();
        for mask in 0..(1u32 << bytes.len()) {
            let key: String = bytes.iter().enumerate().map(|(i, ch)| {
                if mask & (1 << i) == 0 { *ch }
                else if *ch == b'_' { b'-' }
                else { ch.to_ascii_uppercase() }
            }).map(char::from).collect();
            aliases.insert(key, json!({"synthetic": true}));
        }
        for i in 0..bytes.len() {
            for byte in 1u8..=127 {
                let mut neighbor = bytes.to_vec();
                neighbor[i] = byte;
                aliases.insert(String::from_utf8(neighbor).unwrap(), json!(7));
            }
        }
    }
    aliases.insert("ѕecret".into(), json!("synthetic Unicode lookalike"));
    let alias_count = aliases.len();
    let a = node(Value::Object(aliases));
    assert_eq!(apply(a.clone(), before::redact_sensitive_values).0,
               apply(a, after::redact_sensitive_values).0);

    let sample = json!({"label": "row", "aPi-kEy": "synthetic", "password_": 7, "ѕecret": null});
    let mut payload = node(sample.clone());
    payload["input"] = json!({"event": node(sample.clone())});
    payload["output"] = node(sample.clone());
    payload["messages"] = json!((0..5000).map(|i| json!({"index": i, "content": [{"type": "text",
          "text": "synthetic message", "metadata": sample.clone()}]})).collect::<Vec<_>>());
    let baseline = apply(payload.clone(), before::redact_sensitive_values);
    let candidate = apply(payload, after::redact_sensitive_values);
    assert!(baseline.1 && candidate.1);
    assert_eq!(serde_json::to_vec(&baseline.0).unwrap(), serde_json::to_vec(&candidate.0).unwrap());
    assert!(before::contains_redacted_sensitive_value(&baseline.0));
    assert!(after::contains_redacted_sensitive_value(&candidate.0));
    assert!(candidate.2 < baseline.2);
    println!("alias keys: {alias_count}; exact encoded output: {} bytes",
             serde_json::to_vec(&candidate.0).unwrap().len());
    println!("allocations/reallocations: {} -> {}; requested bytes: {} -> {}",
             baseline.2, candidate.2, baseline.3, candidate.3);
}
