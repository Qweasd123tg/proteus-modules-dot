// Run as an example binary of the headless proteus-tabs crate.
use proteus_tabs::{Edge, TabLayout};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};
struct Meter;
static ALLOCATIONS: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        ALLOCATIONS.fetch_add(1, Relaxed);
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}
#[global_allocator]
static ALLOC: Meter = Meter;

fn main() {
    let mut layout = TabLayout::default();
    layout.open("chat:/synthetic", |_| false);
    for n in 0..127 {
        let id = format!("files:doc-{n}.txt");
        let previous = layout.focused;
        layout.open(&id, |_| false);
        let edge = if n % 2 == 0 { Edge::Right } else { Edge::Bottom };
        layout.split(&id, previous, edge);
    }
    assert_eq!(layout.pane_count(), 128);
    layout.validate().unwrap();
    let from = "files:doc-89.txt";
    let to = "files:doc-renamed.txt";
    layout.set_pinned(from, true);
    let focus = layout.focused;
    let pane = layout.pane_of(from).unwrap();
    let alloc_start = ALLOCATIONS.load(Relaxed);
    layout.retarget_document(from, to);
    let allocated = ALLOCATIONS.load(Relaxed) - alloc_start;
    assert_eq!(layout.pane_of(to), Some(pane));
    assert_eq!(layout.focused, focus);
    assert!(layout.is_pinned(to) && !layout.contains(from));
    layout.validate().unwrap();
    eprintln!("{allocated} allocation calls during one rename");
    println!("{layout:?}");
}
