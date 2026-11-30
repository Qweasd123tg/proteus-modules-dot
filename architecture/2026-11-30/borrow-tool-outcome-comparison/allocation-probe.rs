
#[cfg(test)]
mod outcome_allocation_probe {
    use super::*;
    use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell};
    use std::hint::black_box;
    use proteus_contracts::domain::ToolContent;

    thread_local! {
        static TRACK: Cell<Option<(isize, isize)>> = const { Cell::new(None) };
    }

    fn add(change: isize) {
        let _ = TRACK.try_with(|track| {
            if let Some((current, peak)) = track.get() {
                let current = current + change;
                track.set(Some((current, peak.max(current))));
            }
        });
    }

    struct CountRequestedBytes;
    #[global_allocator]
    static ALLOC: CountRequestedBytes = CountRequestedBytes;

    // SAFETY: allocation semantics are exactly System's. Tracking only touches
    // a non-allocating thread-local Cell; only the fixture thread is enabled.
    unsafe impl GlobalAlloc for CountRequestedBytes {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            let ptr = unsafe { System.alloc(layout) };
            if !ptr.is_null() { add(layout.size() as isize); }
            ptr
        }

        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) };
            add(-(layout.size() as isize));
        }

        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            let ptr = unsafe { System.realloc(ptr, layout, size) };
            if !ptr.is_null() { add(size as isize - layout.size() as isize); }
            ptr
        }
    }

    fn baseline(a: &ToolResult, b: &ToolResult) -> bool {
        let mut a = a.clone();
        let mut b = b.clone();
        for result in [&mut a, &mut b] {
            if let Some(metadata) = result.metadata.as_object_mut() {
                metadata.remove("duration_ms");
            }
        }
        a == b
    }

    #[test]
    fn borrowed_outcome_does_not_allocate_copies_of_tool_outputs() {
        let mut accepted = ToolResult::ok("fixture".into(), "a".repeat(3 * 1024 * 1024));
        accepted.content.push(ToolContent::Json {
            value: serde_json::json!({"preview":"b".repeat(512 * 1024)}),
        });
        accepted.metadata = serde_json::json!({"duration_ms":5,"other":[null,123]});
        let mut joined = accepted.clone();
        joined.metadata["duration_ms"] = 11.into();
        let run = |compare: fn(&ToolResult, &ToolResult) -> bool| {
            TRACK.with(|track| track.set(Some((0, 0))));
            let same = black_box(compare(black_box(&accepted), black_box(&joined)));
            let peak = TRACK.with(|track| track.replace(None).unwrap().1);
            assert!(same);
            peak
        };
        let before = run(baseline);
        let after = run(ToolResult::same_outcome_ignoring_duration);
        assert!(before >= 7 * 1024 * 1024, "{before}");
        assert_eq!(after, 0);
        println!("OUTCOME {before} {after}");
    }
}
