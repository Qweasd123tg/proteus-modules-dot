
// Append to packages/git/src/changes.rs on an expendable copy. Do not ship
// this instrumentation in the package.
#[cfg(test)]
mod header_allocation_probe {
    use super::*;
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::cell::Cell;

    #[derive(Clone, Copy, Default, Debug)]
    struct Counts {
        calls: usize,
        requested: usize,
    }

    thread_local! {
        static TRACKER: Cell<Option<Counts>> = const { Cell::new(None) };
    }

    struct Counted;
    #[global_allocator]
    static ALLOCATOR: Counted = Counted;

    fn request(bytes: usize) {
        let _ = TRACKER.try_with(|tracker| {
            if let Some(mut counts) = tracker.get() {
                counts.calls += 1;
                counts.requested += bytes;
                tracker.set(Some(counts));
            }
        });
    }

    unsafe impl GlobalAlloc for Counted {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            request(layout.size());
            unsafe { System.alloc(layout) }
        }

        unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
            request(layout.size());
            unsafe { System.alloc_zeroed(layout) }
        }

        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            request(size);
            unsafe { System.realloc(ptr, layout, size) }
        }

        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    fn measure<T>(run: impl FnOnce() -> T) -> (T, Counts) {
        TRACKER.with(|tracker| {
            assert!(tracker.replace(Some(Counts::default())).is_none());
            let output = run();
            (output, tracker.replace(None).unwrap())
        })
    }

    #[test]
    fn protected_page_header_allocation_fixture() {
        for n in [0, 1, 10, 40] {
            let entries: Vec<_> = (0..n)
                .map(|i| json!({"path":format!("a-{i} 🧪.txt"),
                    "status":if i % 2 == 0 { "modified" } else { "status \r\n雪" },
                    "revision":"fixture"}))
                .collect();
            let replies: Vec<_> = (0..n)
                .map(|i| {
                    let reply = WorkingDiff::shared(json!({
                        "path":format!("source/{i}\0𐐷\r\n\t"),
                        "kind": (["text","binary","too_large","unavailable"][i % 4]),
                        "patch":"+normal \t patch λ\n","revision":"fixture"
                    }));
                    assert!(reply.encoded_patch_bytes(10_000).is_some());
                    reply
                })
                .collect();
            let mut page = Page { parts: Vec::with_capacity(n), ..Page::default() };
            let mut replies = replies.iter();
            let (ready, load) = measure(|| page.load(&entries, |_path, _revision| {
                Ok(Rc::clone(replies.next().unwrap()))
            }));
            let (view, render) = measure(|| page.content(&entries, ready));
            assert!(ready);
            assert_eq!(page.parts.len(), n);
            assert_eq!(view["files"].as_array().unwrap().len(), n);
            println!("probe rows={n} budget={} bytes={} load={}/{} render={}/{}",
                page.remaining(), view.to_string().len(),
                load.calls, load.requested, render.calls, render.requested);
        }
    }
}
