#![allow(dead_code)]
use proteus_contracts::{domain, model_standard};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    sync::atomic::{AtomicBool, AtomicIsize, Ordering::Relaxed},
};
struct Watch;
#[global_allocator]
static ALLOCATOR: Watch = Watch;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static LIVE: AtomicIsize = AtomicIsize::new(0);
static PEAK: AtomicIsize = AtomicIsize::new(0);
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
            record(l.size() as isize)
        }
        p
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc_zeroed(l) };
        if !p.is_null() {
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
            record(n as isize - l.size() as isize)
        }
        p
    }
}

mod adapters {
    include!("token_counter.rs");
    #[path = "../model/model-pack/src/adapters/anthropic/adapter_probe.rs"]
    mod anthropic;
    pub(super) use anthropic::run;
}
fn main() {
    adapters::run();
}
