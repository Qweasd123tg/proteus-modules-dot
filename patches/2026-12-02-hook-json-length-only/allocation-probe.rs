use proteus_contracts::storage::journal::{JournalEntry, JournalKind};
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

struct Stats;

static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static REQUESTS: AtomicUsize = AtomicUsize::new(0);
static REQUESTED: AtomicUsize = AtomicUsize::new(0);

fn added(bytes: usize) {
    let active = LIVE.fetch_add(bytes, Relaxed) + bytes;
    PEAK.fetch_max(active, Relaxed);
}

unsafe impl GlobalAlloc for Stats {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let ptr = unsafe { System.alloc(layout) };
        if !ptr.is_null() {
            REQUESTS.fetch_add(1, Relaxed);
            REQUESTED.fetch_add(layout.size(), Relaxed);
            added(layout.size());
        }
        ptr
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(ptr, layout) };
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let new = unsafe { System.realloc(ptr, layout, size) };
        if !new.is_null() {
            REQUESTS.fetch_add(1, Relaxed);
            REQUESTED.fetch_add(size, Relaxed);
            if size > layout.size() {
                added(size - layout.size());
            } else {
                LIVE.fetch_sub(layout.size() - size, Relaxed);
            }
        }
        new
    }
}

#[global_allocator]
static GLOBAL: Stats = Stats;

fn measure<T>(f: impl FnOnce() -> T) -> (T, (usize, usize, usize)) {
    let before = LIVE.load(Relaxed);
    PEAK.store(before, Relaxed);
    REQUESTS.store(0, Relaxed);
    REQUESTED.store(0, Relaxed);
    let v = f();
    (v, (PEAK.load(Relaxed) - before, REQUESTS.load(Relaxed), REQUESTED.load(Relaxed)))
}

fn main() {
    let mut a = std::env::args_os().skip(1);
    let source = std::fs::read(a.next().unwrap()).unwrap();
    let dest = a.next().unwrap();
    let (trace, read) = measure(|| JournalEntry::from_stored_kind_and_bytes(JournalKind::HookInvoked, &source).unwrap());
    let (value, write) = measure(|| trace.stored_payload_value().unwrap());
    let result = serde_json::to_vec(&value).unwrap();
    let again = JournalEntry::from_stored_kind_and_bytes(JournalKind::HookInvoked, &result).unwrap();
    assert_eq!(again, trace);
    std::fs::write(dest, &result).unwrap();
    println!("encoding={} bytes={} decode(additional_peak,requests,requested_bytes)={read:?} encode(additional_peak,requests,requested_bytes)={write:?}",
             value["encoding"], result.len());
}
