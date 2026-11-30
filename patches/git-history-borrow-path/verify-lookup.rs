#[cfg(test)]
mod history_lookup_fixture {
    use super::*;
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::cell::Cell;
    use std::hint::black_box;

    thread_local! {
        static COUNT: Cell<Option<usize>> = const { Cell::new(None) };
    }

    struct CountLookup;
    #[global_allocator]
    static ALLOC: CountLookup = CountLookup;
    unsafe impl GlobalAlloc for CountLookup {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            let _ = COUNT.try_with(|count| {
                if let Some(n) = count.get() {
                    count.set(Some(n + 1));
                }
            });
            unsafe { System.alloc(layout) }
        }
        unsafe fn dealloc(&self, pointer: *mut u8, layout: Layout) {
            unsafe { System.dealloc(pointer, layout) }
        }
    }

    #[test]
    fn measure_history_lookup() {
        let mut cache = HistoryCache::default();
        let path = "src/пример.rs";
        let different_path = "src/другой.rs";
        let stored = Arc::new(proteus_extension::json!({"patch":"fixture"}));
        cache.insert_commit("short", Arc::new(proteus_extension::json!({
            "hash":"full", "short":"short"
        })));
        cache.insert_diff("full", path, stored.clone());

        COUNT.set(Some(0));
        let hit = black_box(cache.diff("short", black_box(path)));
        let hit_allocs = COUNT.replace(None).unwrap();
        COUNT.set(Some(0));
        let miss = black_box(cache.diff("short", black_box(different_path)));
        let miss_allocs = COUNT.replace(None).unwrap();

        assert!(Arc::ptr_eq(&hit.unwrap(), &stored));
        assert!(miss.is_none());
        assert!(Arc::ptr_eq(&cache.diff("full", path).unwrap(), &stored));
        println!("LOOKUP_ALLOCATIONS hit={hit_allocs} miss={miss_allocs}");
    }
}
