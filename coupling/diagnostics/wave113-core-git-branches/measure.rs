//! Build exact extracted branch projection functions around a fixture Git reader.
use anyhow::{Result, ensure};
use bytes::Bytes;
use serde::Serialize;
use std::{cell::RefCell, num::ParseIntError, path::Path, fmt::Write};

mod old;
mod new;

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


const MAX_ENTRIES: usize = 1000;

struct Output {
    bytes: Vec<u8>,
    success: bool,
    truncated: bool,
}

thread_local! {
    static OUTPUT: RefCell<Option<Vec<u8>>> = const { RefCell::new(None) };
}

fn run(_: &Path, args: &[&str]) -> Result<Output> {
    let bytes = match args[0] {
        "symbolic-ref" => b"refs/heads/synthetic/branch-0001\n".to_vec(),
        "for-each-ref" => OUTPUT.with_borrow_mut(|buffer| buffer.take().unwrap()),
        _ => unreachable!("fixture does not run Git"),
    };
    Ok(Output {
        bytes,
        success: true,
        truncated: false,
    })
}

fn repository(_: &Path) -> Result<bool> {
    Ok(true)
}

fn setup(rows: usize) -> usize {
    let mut text = String::new();
    for i in 0..rows {
        let upstream = match i % 3 {
            0 => "",
            _ => "origin/branch",
        };
        writeln!(
            text,
            "synthetic/branch-{i:04}\0{upstream}\0{}\0Author É.\0Subject \"with quotes\" and \\ slash; метаданные {i:04}",
            1_700_000_000 + i,
        )
        .unwrap();
    }
    let len = text.len();
    OUTPUT.with_borrow_mut(|buffer| {
        assert!(buffer.is_none());
        *buffer = Some(text.into_bytes());
    });
    len
}

fn measure(rows: usize, label: &str, render: impl FnOnce() -> Result<Bytes>, expected: &Bytes) {
    let raw_size = setup(rows);
    let floor = LIVE.load(Relaxed);
    PEAK.store(floor, Relaxed);
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    let output = black_box(render().unwrap());
    assert_eq!(&output, expected);
    let calls = CALLS.load(Relaxed);
    let bytes = BYTES.load(Relaxed);
    let extra = PEAK.load(Relaxed) - floor;
    println!(
        "rows={rows:4} raw={raw_size:6} json={:6} {label} alloc/realloc={calls:5} requested={bytes:8} extra_live_peak={extra:8}",
        output.len(),
    );
}

fn main() {
    for rows in [1, 50, 1_000] {
        setup(rows);
        let expected = old::replay().unwrap();
        measure(rows, "old", old::replay, &expected);
        measure(rows, "new", new::replay, &expected);
    }
}
