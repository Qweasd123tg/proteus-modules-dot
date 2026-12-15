// Isolated requested live bytes only. No app, GPU, Node or allocator metadata.
use serde_json::{Value, json};
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

mod cache {
    include!(env!("CACHE_SRC"));
}

static LIVE: AtomicUsize = AtomicUsize::new(0);
static ALLOCS: AtomicUsize = AtomicUsize::new(0);
struct Tracked;
// SAFETY: forward blocks unchanged to System and account only successful requests.
unsafe impl GlobalAlloc for Tracked {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(layout) };
        if !p.is_null() {
            LIVE.fetch_add(layout.size(), Relaxed);
            ALLOCS.fetch_add(1, Relaxed);
        }
        p
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(p, layout) };
    }
    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let out = unsafe { System.realloc(p, layout, size) };
        if !out.is_null() {
            LIVE.fetch_sub(layout.size(), Relaxed);
            LIVE.fetch_add(size, Relaxed);
            ALLOCS.fetch_add(1, Relaxed);
        }
        out
    }
}
#[global_allocator]
static TRACKER: Tracked = Tracked;
fn render(key: String) -> anyhow::Result<(String, Arc<Value>)> {
    Ok((key, Arc::new(json!("X".repeat(4096)))))
}
fn main() {
    println!("views keys steady_bytes opens churn_calls churn_bytes");
    for count in [1, 8, 16, 128, 1024] {
        let views: Vec<_> = (0..count).map(|i| format!("view{i:04}")).collect();
        for keys in [1, 8, count] {
            if keys > count {
                continue;
            }
            let mut c = cache::Cache::default();
            assert!(!c.has_views());
            let before = LIVE.load(Relaxed);
            let start = ALLOCS.load(Relaxed);
            for (i, v) in views.iter().enumerate() {
                c.resolve(format!("key{:04}", i % keys), v, render).unwrap();
            }
            let bytes = LIVE.load(Relaxed) - before;
            let opens = ALLOCS.load(Relaxed) - start;
            let start = ALLOCS.load(Relaxed);
            for i in 0..1024 {
                let v = &views[i % count];
                c.resolve(format!("key{:04}", (i + 1) % keys), v, render)
                    .unwrap();
            }
            let churn = ALLOCS.load(Relaxed) - start;
            let after = LIVE.load(Relaxed) - before;
            drop(c);
            assert_eq!(LIVE.load(Relaxed), before);
            println!("{count} {keys} {bytes} {opens} {churn} {after}");
        }
    }
}
