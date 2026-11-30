
// Append to sdk/src/analytics.rs. For stock replace QUERY_KEY with format!("{query:?}").
// For candidate use query.iter().map(|&(key, value)| (key.into(), value.into())).collect().
#[cfg(test)]
mod hit_allocation_probe {
    use super::*;
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::cell::Cell;

    thread_local! {
        static TRACKING: Cell<bool> = const { Cell::new(false) };
        static ALLOCS: Cell<usize> = const { Cell::new(0) };
    }

    struct Counter;
    fn record_alloc() {
        if TRACKING.try_with(Cell::get).unwrap_or(false) {
            let _ = ALLOCS.try_with(|n| n.set(n.get() + 1));
        }
    }
    // SAFETY: every operation is forwarded to System with the caller's arguments.
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            record_alloc();
            unsafe { System.alloc(layout) }
        }
        unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
            record_alloc();
            unsafe { System.alloc_zeroed(layout) }
        }
        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            record_alloc();
            unsafe { System.realloc(ptr, layout, size) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }
    #[global_allocator]
    static ALLOCATOR: Counter = Counter;

    #[test]
    fn count_ordered_warm_hits() {
        let mut analytics = Analytics::new(None);
        let mut host = Host::default();
        host.session = Some("/fixture".into());
        let query = [("turn_id", "café ☕\\n"), ("turn_id", "second")];
        let key = ("/analysis".into(), host.session.clone(), QUERY_KEY);
        let retained = analytics.remember(key, serde_json::json!({"synthetic": true}));

        ALLOCS.set(0);
        TRACKING.set(true);
        for _ in 0..100 {
            let hit = analytics.fetch_shared(&host, "/analysis", &query, false).unwrap();
            assert!(Arc::ptr_eq(&retained, &hit));
        }
        TRACKING.set(false);
        println!("warm-hit-allocations {}", ALLOCS.get());
    }
}
