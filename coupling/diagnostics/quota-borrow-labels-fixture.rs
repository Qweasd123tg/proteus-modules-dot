// Built next to the exact describe.rs and view.rs with the locked SDK and serde_json.
#![allow(dead_code)]
mod describe;
mod view;

use proteus_extension::{Value, json};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};

const LONG: usize = 65_521;
static TRACK: AtomicBool = AtomicBool::new(false);
static EXACT: AtomicUsize = AtomicUsize::new(0);
struct Count;
#[global_allocator]
static ALLOC: Count = Count;
unsafe impl GlobalAlloc for Count {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        if layout.size() == LONG && TRACK.load(Relaxed) {
            EXACT.fetch_add(1, Relaxed);
        }
        // SAFETY: forwards the unmodified caller layout to the system allocator.
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        // SAFETY: forwards the unmodified allocation to the same allocator.
        unsafe { System.dealloc(ptr, layout) }
    }
}

fn count<T>(project: impl FnOnce() -> T) -> (T, usize) {
    EXACT.store(0, Relaxed);
    TRACK.store(true, Relaxed);
    let result = project();
    TRACK.store(false, Relaxed);
    (result, EXACT.load(Relaxed))
}

fn main() {
    let plan = json!({"plan":"P".repeat(LONG)});
    let credits = json!({"credits":{"balance":"C".repeat(LONG)}});
    let (summary, plan_allocations) = count(|| describe::describe(&plan, 0., false));
    assert_eq!(
        summary.lines[0].strip_prefix("План: "),
        plan["plan"].as_str()
    );
    let (summary, credit_badge_allocations) = count(|| describe::describe(&credits, 0., false));
    assert_eq!(
        summary.lines[0].strip_prefix("Кредиты: "),
        credits["credits"]["balance"].as_str()
    );
    let ((nodes, _remaining), credit_popup_allocations) =
        count(|| view::render(&credits, None, 0., false));
    assert_eq!(
        nodes[0]["children"][0]["text"].as_str(),
        credits["credits"]["balance"].as_str()
    );
    eprintln!(
        "exact {LONG} B allocation requests: plan badge={plan_allocations}, credits badge={credit_badge_allocations}, credits detail={credit_popup_allocations}"
    );
    if let Some(expected) = std::env::args().nth(1) {
        let expected: Vec<_> = expected
            .split(',')
            .map(|value| value.parse::<usize>().unwrap())
            .collect();
        assert_eq!(
            [
                plan_allocations,
                credit_badge_allocations,
                credit_popup_allocations
            ],
            expected.as_slice()
        );
    }

    let plans = [
        Value::Null,
        json!(""),
        json!(" λ🧪 "),
        json!(0),
        json!(false),
        json!({"z":u64::MAX,"a":[1.5,null]}),
    ];
    let credits = [
        Value::Null,
        json!({}),
        json!({"available":true}),
        json!({"unlimited":true,"balance":0}),
        json!({"balance":0}),
        json!({"balance":"-0.000e1"}),
        json!({"balance":"2e-999999"}),
        json!({"balance":12.5}),
        json!({"balance":""}),
        json!({"balance":" λ🧪 "}),
        json!({"balance":{"z":1,"nested":[true,null]}}),
        json!("provider text"),
    ];
    for plan in &plans {
        for credits in &credits {
            for hide in [false, true] {
                for rich in [false, true] {
                    let fields = if rich {
                        json!({"buckets":[
                            {"id":"primary", "windows":[{"id":"rolling","used_percent":92.5}]},
                            {"id":"shared","informational":true,"windows":[{"id":"budget","used_percent":100.1,"amount":{"used":9.5,"limit":8,"unit":"USD.h"}}]},
                            {"id":"missing","allowed":false,"windows":[{}]}
                        ], "notices":["notice 🧪", false],"observed_at":0})
                    } else {
                        json!({})
                    };
                    let mut snapshot = fields;
                    snapshot["plan"] = plan.clone();
                    snapshot["credits"] = credits.clone();
                    let summary = describe::describe(&snapshot, 0., hide);
                    let panel = view::render(&snapshot, Some(" fixture model "), 0., hide);
                    println!(
                        "{}",
                        json!([
                            summary.lines,
                            summary.remaining,
                            format!("{:?}", summary.status),
                            panel
                        ])
                    );
                }
            }
        }
    }
}
