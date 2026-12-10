#![allow(dead_code)]
use proteus_contracts::{domain, model_standard};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};
struct Counter;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
#[global_allocator]
static A: Counter = Counter;
fn allocation(n: usize) {
    if ACTIVE.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(n, Relaxed);
    }
}
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        allocation(l.size());
        unsafe { System.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        allocation(l.size());
        unsafe { System.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        allocation(n);
        unsafe { System.realloc(p, l, n) }
    }
}
fn measured<T>(f: impl FnOnce() -> T) -> (T, usize, usize) {
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let result = std::hint::black_box(f());
    ACTIVE.store(false, Relaxed);
    (result, CALLS.load(Relaxed), BYTES.load(Relaxed))
}
mod adapters {
    mod context_render {
        include!("model/model-pack/src/adapters/context_render.rs");
    }
    mod images {
        include!("model/model-pack/src/adapters/images.rs");
    }
    pub(super) mod openai {
        // Load the production files explicitly, preserving their visibility boundaries.
        mod hosted_tools {
            include!("model/model-pack/src/adapters/openai/hosted_tools.rs");
        }
        mod model_profile {
            include!("model/model-pack/src/adapters/openai/model_profile.rs");
        }
        mod compaction {
            include!("compaction_body.rs");
        }
        use compaction::default_support as default_compaction_support;
        include!("prompt_cache.rs");

        mod request {
            include!("model/model-pack/src/adapters/openai/request.rs");
        }
        include!("metadata_probe.rs");
    }
}
fn main() {
    adapters::openai::run()
}
