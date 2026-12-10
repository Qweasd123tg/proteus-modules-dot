//! Allocation witness for the exact native manifest projection APIs.
use proteus_contracts::domain::ModuleManifest;
use proteus_core::core::{AppConfig, ModuleCatalog};
use serde_json::{Map, Value, json};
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

fn fixture(rows: usize) -> ModuleCatalog {
    let components: Map<String, Value> = (0..rows)
        .map(|i| {
            let id = format!("synthetic-{i:04}");
            let description = format!("Fixture {i:04} • Модуль: {}", "label / ".repeat(12));
            let mut exports = Map::new();
            exports.insert(id.clone(), json!({ "description": description }));
            let kind = ["model", "context", "workflow"][i % 3];
            (
                id,
                json!({
                    "command": "component-fixture-does-not-exist",
                    "exports": {kind: exports},
                }),
            )
        })
        .collect();
    let config: AppConfig = serde_json::from_value(json!({"components": components})).unwrap();
    ModuleCatalog::from_config(&config).unwrap()
}

fn measure(rows: usize, label: &str, expected: &[ModuleManifest]) {
    let catalog = fixture(rows);
    let floor = LIVE.load(Relaxed);
    PEAK.store(floor, Relaxed);
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    match label {
        "old" => {
            let output = black_box(catalog.manifests());
            assert_eq!(output, expected);
            black_box((catalog, output));
        }
        "new" => {
            let output = black_box(catalog.into_manifests());
            assert_eq!(output, expected);
            black_box(output);
        }
        _ => unreachable!(),
    }
    let calls = CALLS.load(Relaxed);
    let bytes = BYTES.load(Relaxed);
    let extra = PEAK.load(Relaxed) - floor;
    println!(
        "rows={rows:4} {label} alloc/realloc={calls:6} requested={bytes:8} extra_live_peak={extra:8}"
    );
}

fn main() {
    for rows in [0, 1, 100, 1000] {
        let expected = fixture(rows).manifests();
        for label in ["old", "new"] {
            measure(rows, label, &expected);
        }
    }
}
