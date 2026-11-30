// Copy the exact Cursor sources from both worktrees into stock/ and candidate/.
use std::{
    alloc::{GlobalAlloc, Layout, System},
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

#[path = "stock/pending.rs"]
mod stock;
#[path = "candidate/pending.rs"]
mod candidate;
#[path = "candidate/stream_revision.rs"]
mod stream_revision;

struct Meter;
static ALLOCATION_CALLS: AtomicUsize = AtomicUsize::new(0);

unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        ALLOCATION_CALLS.fetch_add(1, Relaxed);
        unsafe { System.alloc(layout) }
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}

#[global_allocator]
static ALLOC: Meter = Meter;

fn main() {
    const UPDATES: u64 = 10_000;
    macro_rules! exercise {
        ($module:ident) => {{
            let mut cursor = $module::PendingCursor::default();
            cursor.begin_connection();
            let ticket = cursor.read_ticket();
            assert!(!cursor.accept_read(ticket, "session", "stream", 0));
            assert!(cursor.accept_stream("session", "stream", 0));
            let start = ALLOCATION_CALLS.load(Relaxed);
            for seq in 1..=UPDATES {
                assert!(cursor.accept_stream("session", "stream", seq));
                assert!(!cursor.accept_read(ticket, "session", "stream", seq));
            }
            let count = ALLOCATION_CALLS.load(Relaxed) - start;
            cursor.begin_connection();
            assert!(!cursor.accept_read(ticket, "session", "stream", UPDATES + 1));
            count
        }};
    }
    let before = exercise!(stock);
    let after = exercise!(candidate);
    assert_eq!(before, 2 * UPDATES as usize);
    assert_eq!(after, 0);
    println!("{UPDATES} accepted updates: {before} → {after} allocation calls");
}
