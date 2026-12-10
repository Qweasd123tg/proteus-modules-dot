//! Compare the exact CLI warning functions with a synthetic directory.
use std::path::{Path, PathBuf};
mod new;

static FILE_CHECKS: AtomicUsize = AtomicUsize::new(0);

fn metadata_is_file(path: &Path) -> bool {
    FILE_CHECKS.fetch_add(1, Relaxed);
    path.is_file()
}
mod old;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

struct Counting;
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);

fn record(bytes: usize, released: usize) {
    CALLS.fetch_add(1, Relaxed);
    BYTES.fetch_add(bytes, Relaxed);
    let current = LIVE
        .fetch_update(Relaxed, Relaxed, |live| Some(live - released + bytes))
        .unwrap()
        - released
        + bytes;
    PEAK.fetch_max(current, Relaxed);
}

unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let pointer = unsafe { System.alloc(layout) };
        if !pointer.is_null() {
            record(layout.size(), 0);
        }
        pointer
    }

    unsafe fn dealloc(&self, pointer: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(pointer, layout) };
    }

    unsafe fn realloc(&self, pointer: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let pointer = unsafe { System.realloc(pointer, layout, size) };
        if !pointer.is_null() {
            record(size, layout.size());
        }
        pointer
    }
}

#[global_allocator]
static ALLOC: Counting = Counting;

fn count(path: &Path, label: &str, expected: &str, warning: impl FnOnce(&Path) -> Option<String>) {
    let floor = LIVE.load(Relaxed);
    PEAK.store(floor, Relaxed);
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    FILE_CHECKS.store(0, Relaxed);
    let output = black_box(warning(path).unwrap());
    assert_eq!(output, expected);
    let calls = CALLS.load(Relaxed);
    let bytes = BYTES.load(Relaxed);
    let extra = PEAK.load(Relaxed) - floor;
    println!(
        "fixture={} warning={} {label} calls={calls:5} requested={bytes:8} extra_live_peak={extra:8} metadata_checks={checks:4}",
        path.parent()
            .unwrap()
            .file_name()
            .unwrap()
            .to_string_lossy(),
        output.len(),
        checks = FILE_CHECKS.load(Relaxed)
    );
}

fn main() {
    let mut args = std::env::args_os().skip(1);
    let mode = args.next().unwrap();
    let path = PathBuf::from(args.next().unwrap());
    match mode.to_str().unwrap() {
        "compare" => {
            let expected = old::mixed_config_files_warning(black_box(&path)).unwrap();
            count(&path, "old", &expected, old::mixed_config_files_warning);
            count(&path, "new", &expected, new::mixed_config_files_warning);
        }
        "old" => {
            black_box(old::mixed_config_files_warning(&path)).unwrap();
        }
        "new" => {
            black_box(new::mixed_config_files_warning(&path)).unwrap();
        }
        _ => unreachable!(),
    }
}
