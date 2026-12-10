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
static CALLS: AtomicUsize = AtomicUsize::new(0);
static REQUESTED: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicIsize = AtomicIsize::new(0);
fn record_request(bytes: usize) {
    if ACTIVE.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        REQUESTED.fetch_add(bytes, Relaxed);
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
            record_request(l.size());
            record(l.size() as isize)
        }
        p
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc_zeroed(l) };
        if !p.is_null() {
            record_request(l.size());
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
            record_request(n);
            record(n as isize - l.size() as isize)
        }
        p
    }
}

mod adapters {
    fn usable_catalog_label(label: &str) -> bool {
        !label.trim().is_empty()
    }
    #[path = "../model/model-pack/src/adapters/openai/go/catalog_probe.rs"]
    mod go;
}
