#![allow(dead_code)]
use std::{
    alloc::{GlobalAlloc, Layout, System},
    sync::atomic::{AtomicBool, AtomicIsize, AtomicUsize, Ordering::Relaxed},
};
struct Watch;
#[global_allocator]
static ALLOCATOR: Watch = Watch;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static LIVE: AtomicIsize = AtomicIsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicIsize = AtomicIsize::new(0);
fn request(n: usize) {
    if ACTIVE.load(Relaxed) {
        BYTES.fetch_add(n, Relaxed);
        CALLS.fetch_add(1, Relaxed);
    }
}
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
            request(l.size());
            record(l.size() as isize)
        }
        p
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc_zeroed(l) };
        if !p.is_null() {
            request(l.size());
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
            request(n);
            record(n as isize - l.size() as isize)
        }
        p
    }
}

#[path = "model/model-pack/src/adapters/openai/go/quota.rs"]
mod quota;
use serde_json::{Value, json};
fn model(i: usize) -> Value {
    json!({"providerID":"fixture","modelID":format!("fixture-model-{i}"),"name":format!("Fixture α β {i}"),"spentDollars":1.25})
}
fn rule(i: usize, per: &str, scopes: usize, count: usize) -> Value {
    let models: Vec<_> = (0..count).map(model).collect();
    json!({
       "ruleID":format!("fixture-rule-{i}"),"limitDollars":20.0,"spentDollars":4.0,
       "scope":if scopes%2==0 {"combined"} else {"each"},"per":per,
       "coverage":if scopes/2==0 {"all"} else {"models"},
       "models":models,"vendors":[{"id":"svc","name":"σύνολο 🦀"}],
       "resetsAt":"2026-11-21T15:00:00+00:00","inputPriceAtLeast":5.0,
       "shared":false,"picked":true
    })
}
fn oracle_wire(raw: &[u8]) -> Value {
    match quota::budgets(raw) {
        Ok(value) => json!({"result":value}),
        Err(error) => json!({"error":format!("{error:#}")}),
    }
}
fn measured(body: &[u8]) -> (usize, usize, isize, isize) {
    BYTES.store(0, Relaxed);
    CALLS.store(0, Relaxed);
    LIVE.store(0, Relaxed);
    PEAK.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let result = std::hint::black_box(quota::budgets(body)).unwrap();
    ACTIVE.store(false, Relaxed);
    let stats = (
        CALLS.load(Relaxed),
        BYTES.load(Relaxed),
        PEAK.load(Relaxed),
        LIVE.load(Relaxed),
    );
    assert!(!result.is_empty());
    stats
}
fn main() {
    let mut fixtures: Vec<Vec<u8>> = vec![];
    for per in ["model", "set", "invalid"] {
        for scope in 0..4 {
            for count in [0, 1, 5] {
                for tweak in 0..12 {
                    let mut sample = rule(0, per, scope, count);
                    let other = rule(1, "set", 2, 1);
                    match tweak {
                        0 => (),
                        1 => sample["scope"] = json!("unsupported"),
                        2 => sample["ruleID"] = json!(" \u{2003}\t"),
                        3 => sample["coverage"] = json!("invalid"),
                        4 => sample["limitDollars"] = json!(-1),
                        5 => sample["limitDollars"] = json!(0),
                        6 => sample["inputPriceAtLeast"] = json!(-0.1),
                        7 => sample["resetsAt"] = json!("1970-01-01T00:00:00Z"),
                        8 => sample["resetsAt"] = json!("not-rfc3339"),
                        9 => sample["vendors"] = json!([{"id":"","name":"empty"}]),
                        10 => sample["models"] = json!([model(0), model(0)]),
                        11 => {
                            let mut m = model(1);
                            m["spentDollars"] = Value::Null;
                            sample["models"] = json!([m]);
                        }
                        _ => unreachable!(),
                    }
                    let a = serde_json::to_vec(&json!([sample.clone(), other])).unwrap();
                    fixtures.push(a);
                    fixtures.push(serde_json::to_vec(&json!([sample.clone(), sample])).unwrap());
                }
            }
        }
    }
    let bad = rule(0, "invalid", 0, 1).to_string();
    let good = rule(2, "set", 2, 2).to_string();
    for raw in [
        "[".to_owned(),
        "[]".to_owned(),
        "{}".to_owned(),
        "null".to_owned(),
        "[{}]".to_owned(),
        "[true]".to_owned(),
        format!("[{bad},{{}}]"),
        format!("[{bad},null]"),
        format!("[{bad},"),
        format!("[{bad}] null"),
        format!("[{good}] {{}}"),
        format!("[{bad},{good}]"),
        format!("[{good},{bad}]"),
        format!("[{good},{bad},{}]", r#"{"ruleID":"bad later"}"#),
    ] {
        fixtures.push(raw.into_bytes());
    }
    let mut unicode = rule(3, "set", 2, 2);
    unicode["ruleID"] = json!("é 🙃 \0\t");
    unicode["models"][1]["name"] = json!("a \u{2003} end ");
    fixtures.push(serde_json::to_vec(&json!([unicode])).unwrap());

    let results: Vec<_> = fixtures.iter().map(|raw| oracle_wire(raw)).collect();
    println!(
        "{} exact budget content and precedence fixtures",
        results.len()
    );
    std::fs::write(
        std::env::args_os().nth(1).unwrap(),
        serde_json::to_vec(&results).unwrap(),
    )
    .unwrap();
    for (label, per, rows, models) in [
        ("small set", "set", 3, 3),
        ("dense set", "set", 256, 32),
        ("dense per-model", "model", 128, 32),
    ] {
        let input = serde_json::to_vec(
            &(0..rows)
                .map(|i| rule(i, per, 2, models))
                .collect::<Vec<_>>(),
        )
        .unwrap();
        let _ = quota::budgets(&input).unwrap();
        let stats = measured(&input);
        println!(
            "{label}, raw_len {}: alloc/realloc {}, requested bytes {}, peak-live {}, retained {}",
            input.len(),
            stats.0,
            stats.1,
            stats.2,
            stats.3
        );
    }
}
