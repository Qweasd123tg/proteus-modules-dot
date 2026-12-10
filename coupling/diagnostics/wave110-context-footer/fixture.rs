use proteus_extension::{Value, json};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    env,
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

#[path = "packages/context/src/view.rs"]
mod view;
#[path = "packages/context/src/window.rs"]
mod window;

struct Counting;
static CALLS: AtomicUsize = AtomicUsize::new(0);
static REQUESTED_BYTES: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        REQUESTED_BYTES.fetch_add(l.size(), Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, size: usize) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        REQUESTED_BYTES.fetch_add(size, Relaxed);
        unsafe { System.realloc(p, l, size) }
    }
}
#[global_allocator]
static ALLOCATOR: Counting = Counting;

fn snapshot(actual: Value, estimated: Value, limit: Value, trigger: Value) -> Value {
    json!({"latest_usage":{"actual":{"input_tokens":actual},"estimated_input_tokens":estimated,
        "max_input_tokens":limit,"compaction_trigger_tokens":trigger,
        "categories":[{"name":"instructions","tokens":5},{"name":"сводка_日本","tokens":4},
            {"name":"provider_cache_read","tokens":10}]},
            "history":{"estimated_tokens":14}})
}

fn main() {
    match env::args().nth(1).as_deref() {
        Some("oracle") => {
            for actual in [Value::Null, json!(-1), json!(0), json!(25), json!(i64::MAX)] {
                for estimated in [Value::Null, json!(0), json!(30)] {
                    for max in [Value::Null, json!(0), json!(100), json!(64_000)] {
                        for trigger in [Value::Null, json!(0), json!(80), json!(56_000)] {
                            let inputs =
                                snapshot(actual.clone(), estimated.clone(), max.clone(), trigger);
                            for can_hide in [false, true] {
                                println!("{}", Value::Array(view::render(&inputs, can_hide)));
                            }
                        }
                    }
                }
            }
        }
        Some("counts") => {
            for (name, max, trigger) in [
                ("none", Value::Null, Value::Null),
                ("maximum", json!(100), Value::Null),
                ("trigger", Value::Null, json!(80)),
                ("both", json!(100), json!(80)),
                ("grouped-both", json!(64000), json!(56000)),
            ] {
                let inputs = snapshot(json!(25), Value::Null, max, trigger);
                let before = CALLS.load(Relaxed);
                let original_bytes = REQUESTED_BYTES.load(Relaxed);
                let nodes = black_box(view::render(black_box(&inputs), true));
                let count = CALLS.load(Relaxed) - before;
                let bytes = REQUESTED_BYTES.load(Relaxed) - original_bytes;
                assert!(!nodes.is_empty());
                println!("{name}: {count} {bytes}");
            }
        }
        _ => panic!("oracle/counts"),
    }
}
