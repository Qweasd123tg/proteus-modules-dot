// Private data-structure accounting. No host render, GPUI, or whole-app samples.
// Included under cfg(test) by probe.py, against unmodified production structures.
use crate::{Model, ModelView};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    mem::size_of,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

static LIVE: AtomicUsize = AtomicUsize::new(0);

struct Counter;

#[global_allocator]
static ALLOCATOR: Counter = Counter;

unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let ptr = unsafe { System.alloc(layout) };
        if !ptr.is_null() {
            LIVE.fetch_add(layout.size(), Relaxed);
        }
        ptr
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(ptr, layout) };
    }
}

// Identical private inputs assigned to their owners. No full settings payload.
fn remember(model: &mut Model, address: &str) {
    let route = ("fixture-provider".into(), "fixture-model".into());
    #[cfg(one_view)]
    { model.view(address).fallback_attempt = Some(Box::new(route)); }
    #[cfg(not(one_view))]
    { model.fallback_attempts.insert(address.into(), route); }
}

#[test]
fn model_view_layout_accounting() {
    println!("inline Model={} ModelView={}", size_of::<Model>(), size_of::<ModelView>());
    for n in [0, 1, 2, 4, 16, 128] {
        for kind in ["navigation", "attempt", "overlap", "split"] {
            let before = LIVE.load(Relaxed);
            let mut model = Model::default();
            for i in 0..n {
                let view = format!("fixture-{i:04}");
                let navigation = matches!(kind, "navigation" | "overlap" | "split");
                if navigation {
                    model.view(&view).models_open = true;
                }
                match kind {
                    "attempt" | "overlap" => remember(&mut model, &view),
                    "split" => remember(&mut model, &format!("another-{i:04}")),
                    _ => {}
                }
            }
            black_box(&model);
            let used = LIVE.load(Relaxed) - before;
            drop(model);
            assert_eq!(LIVE.load(Relaxed), before);
            println!("{kind},{n},{used}");
        }
    }
}
