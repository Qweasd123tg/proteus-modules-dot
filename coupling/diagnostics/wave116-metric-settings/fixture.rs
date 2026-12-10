use proteus_extension::{Host, Value, ui::metric_badge};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};

struct Alloc;
static TRACK: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);

fn record(bytes: usize) {
    if TRACK.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(bytes, Relaxed);
    }
}

unsafe impl GlobalAlloc for Alloc {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record(size);
        unsafe { System.realloc(p, layout, size) }
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        unsafe { System.dealloc(p, layout) }
    }
}

#[global_allocator]
static ALLOCATOR: Alloc = Alloc;

fn measure(default_hide: bool, ring: bool) -> Value {
    let host = Host::default();
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    TRACK.store(true, Relaxed);
    let result = black_box(metric_badge::page(
        black_box(&host),
        black_box(default_hide),
        black_box(ring),
    ));
    TRACK.store(false, Relaxed);
    println!("WORK {default_hide} {ring} {} {}", CALLS.load(Relaxed), BYTES.load(Relaxed));
    result
}
fn main() {
    for default_hide in [false,true] {
        for ring in [false,true] {
            let shown=measure(default_hide,ring);
            let children=shown["children"].as_array().unwrap();
            assert_eq!(children.len(),if ring {2} else {1});
            assert!(children[0].get("reset").is_none());
            assert_eq!(children[0]["control"]["options"][0]["selected"],default_hide);
            assert_eq!(children[0]["control"]["options"][1]["selected"],!default_hide);
            assert_eq!(children[0]["control"]["action"],"hide_when_empty");
            if ring {
                assert_eq!(children[1]["control"]["options"].as_array().unwrap().len(),3);
                assert_eq!(children[1]["control"]["options"][0]["selected"],true);
            }
            println!("WIRE {shown}");
        }
    }
}
