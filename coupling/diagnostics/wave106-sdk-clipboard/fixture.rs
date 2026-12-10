use proteus_extension::Host;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    env,
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

static ALLOCATIONS: AtomicUsize = AtomicUsize::new(0);
static MIN_SIZE: AtomicUsize = AtomicUsize::new(usize::MAX);
struct Counting;
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        if l.size() >= MIN_SIZE.load(Relaxed) {
            ALLOCATIONS.fetch_add(1, Relaxed);
        }
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        if n >= MIN_SIZE.load(Relaxed) {
            ALLOCATIONS.fetch_add(1, Relaxed);
        }
        unsafe { System.realloc(p, l, n) }
    }
}
#[global_allocator]
static GLOBAL: Counting = Counting;

fn count_write(host: &Host, text: &str, min: usize) -> usize {
    ALLOCATIONS.store(0, Relaxed);
    MIN_SIZE.store(min, Relaxed);
    host.clipboard(black_box(text));
    MIN_SIZE.store(usize::MAX, Relaxed);
    ALLOCATIONS.load(Relaxed)
}

fn main() {
    let host = Host::default();
    for text in [
        "",
        "plain",
        "file:///workspace/папка/雪.rs",
        "'\"\\\r\n\t\0",
        "👩\u{200d}🚀 café \u{2028}",
    ] {
        host.clipboard(text);
    }
    for length in [8191, 8192, 8193] {
        host.clipboard(&"x".repeat(length));
    }
    let large = "🧪 hello, 世界! <#>\r\n".repeat(3200);
    assert!(large.len() > 65_536);
    let normal = count_write(&host, "src/file.rs", 1);
    let large_copies = count_write(&host, &large, large.len());
    let patched = env::args().nth(1).as_deref() == Some("after");
    assert_eq!(
        large_copies,
        usize::from(!patched),
        "whole-payload allocation"
    );
    eprintln!("path_allocations={normal}, large_payload_allocations={large_copies}");
}
