use std::{
    alloc::{GlobalAlloc, Layout, System},
    path::Path,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};
struct Meter;
static CALLS: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
fn grew(n: usize) {
    PEAK.fetch_max(LIVE.fetch_add(n, Relaxed) + n, Relaxed);
}
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let result = unsafe { System.alloc(layout) };
        if !result.is_null() {
            CALLS.fetch_add(1, Relaxed);
            grew(layout.size());
        }
        result
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, n: usize) -> *mut u8 {
        let result = unsafe { System.realloc(ptr, layout, n) };
        if !result.is_null() {
            CALLS.fetch_add(1, Relaxed);
            if n >= layout.size() {
                grew(n - layout.size());
            } else {
                LIVE.fetch_sub(layout.size() - n, Relaxed);
            }
        }
        result
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(ptr, layout) }
    }
}
#[global_allocator]
static ALLOC: Meter = Meter;

mod http {
    mod sessions {
        pub fn percent_decode_query_value(input: &str) -> anyhow::Result<String> {
            Ok(input.to_owned())
        }
    }
    pub mod workspace {
        #[derive(serde::Serialize)]
        struct WorkspaceEntry {
            name: String,
            path: String,
            kind: &'static str,
        }
        mod git {
            pub fn visible_files(
                _: &std::path::Path,
                _: usize,
            ) -> anyhow::Result<Option<(Vec<String>, bool)>> {
                Ok(None)
            }
        }
        pub mod old {
            include!(concat!(env!("CARGO_MANIFEST_DIR"), "/src/old.inc"));
        }
        pub mod new {
            include!(concat!(env!("CARGO_MANIFEST_DIR"), "/src/new.inc"));
        }
    }
}
fn measure<T>(f: impl FnOnce() -> T) -> (T, usize, usize) {
    let base = LIVE.load(Relaxed);
    PEAK.store(base, Relaxed);
    CALLS.store(0, Relaxed);
    let result = f();
    (result, CALLS.load(Relaxed), PEAK.load(Relaxed) - base)
}
fn main() {
    let root = std::env::args().nth(1).unwrap();
    for query in ["src", "widget 019", "Ω", "missing-this-pattern"] {
        let (old, old_calls, old_peak) =
            measure(|| http::workspace::old::search(Path::new(&root), query.to_owned()).unwrap());
        let (new, new_calls, new_peak) =
            measure(|| http::workspace::new::search(Path::new(&root), query.to_owned()).unwrap());
        let old = serde_json::to_vec(&old).unwrap();
        let new = serde_json::to_vec(&new).unwrap();
        assert_eq!(old, new);
        println!(
            "{query}: allocation_calls {old_calls} -> {new_calls}; peak_live_requested_bytes {old_peak} -> {new_peak}"
        );
    }
}
