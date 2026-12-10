use proteus_contracts::contracts::{ModelCatalog, ModelCatalogEntry};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering::Relaxed},
    },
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

fn fixture(rows: usize) -> ModelCatalog {
    let models = (0..rows)
        .map(|i| ModelCatalogEntry {
            id: format!("sample-{i:04}"),
            display_name: format!("Local model {i:04} • Астра"),
            description: Some("Synthetic multi-byte description • модель".repeat(3)),
            hidden: i % 10 == 0,
            reasoning_efforts: ["low", "medium", "high"].map(str::to_owned).to_vec(),
            default_reasoning_effort: Some("medium".into()),
        })
        .collect();
    let catalog = ModelCatalog { models };
    catalog.validate().unwrap();
    catalog
}

// Extract the ownership/serialization operations only, outside the runtime,
// OS writer, mutex and path handling. serialize drops the encoded Vec when
// the simulated write completes, before the call returns to its caller.
fn persist(catalog: Option<&ModelCatalog>, expected: &[u8]) {
    let bytes = serde_json::to_vec(catalog.unwrap()).unwrap();
    assert_eq!(bytes, expected);
    black_box(&bytes);
}

fn old(catalog: ModelCatalog, write: bool, expected: &[u8]) {
    let cache = Some(catalog.clone());
    if write {
        let disk = Some(catalog.clone());
        persist(disk.as_ref(), expected);
    }
    black_box((cache, Some(catalog)));
}

fn new(catalog: ModelCatalog, write: bool, expected: &[u8]) {
    let catalog = Arc::new(catalog);
    let cache = Some(Arc::clone(&catalog));
    if write {
        let disk = Some(Arc::clone(&catalog));
        persist(disk.as_deref(), expected);
    }
    black_box((cache, Some(Arc::unwrap_or_clone(catalog))));
}

fn run(rows: usize, write: bool, mode: &str) {
    let catalog = fixture(rows);
    let expected = serde_json::to_vec(&catalog).unwrap();
    assert!(expected.len() <= 512 * 1024);
    let floor = LIVE.load(Relaxed);
    PEAK.store(floor, Relaxed);
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    match mode {
        "old" => old(catalog, write, &expected),
        "new" => new(catalog, write, &expected),
        _ => unreachable!(),
    }
    let calls = CALLS.load(Relaxed);
    let bytes = BYTES.load(Relaxed);
    let extra_live_peak = PEAK.load(Relaxed) - floor;
    println!(
        "rows={rows:4} snapshot={write:5} json={:6} {mode} alloc/realloc={calls:5} requested={bytes:8} extra_live_peak={extra_live_peak:8}",
        expected.len()
    );
}

fn main() {
    for rows in [10, 1_000] {
        for write in [true, false] {
            for mode in ["old", "new"] {
                run(rows, write, mode);
            }
        }
    }
}
