use std::{
    alloc::{GlobalAlloc, Layout, System},
    env,
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};
#[path = "sdk/src/format.rs"]
mod formatting;

struct Allocations;
static TOTAL: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Allocations {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        TOTAL.fetch_add(1, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        TOTAL.fetch_add(1, Relaxed);
        unsafe { System.realloc(p, l, n) }
    }
}
#[global_allocator]
static ALLOC: Allocations = Allocations;

fn record(value: Option<i64>) {
    let result = formatting::exact(value);
    if let Some(n) = value {
        assert_eq!(result.replace('\u{202f}', "").parse::<i64>().unwrap(), n);
        let mut groups = result.trim_start_matches('-').split('\u{202f}');
        assert!((1..=3).contains(&groups.next().unwrap().len()));
        assert!(groups.all(|group| group.len() == 3));
    } else {
        assert_eq!(result, "—");
    }
    println!("{value:?}\t{result}");
}

fn main() {
    let _ = (
        formatting::file_icon("src/lib.rs"),
        formatting::tokens(None),
    );
    match env::args().nth(1).as_deref() {
        Some("oracle") => {
            record(None);
            for n in i64::MIN..i64::MIN + 1024 {
                record(Some(n));
            }
            for n in i64::MAX - 1023..=i64::MAX {
                record(Some(n));
            }
            for width in 0..=18 {
                for offset in -8..=8 {
                    let n = 10i64.pow(width) + offset;
                    record(Some(n));
                    record(Some(-n));
                }
            }
            for n in -1024..=1024 {
                record(Some(n));
            }
            let mut seed = 0xf1a1_4b76_5e20_39a7_u64;
            for _ in 0..16384 {
                seed ^= seed << 13;
                seed ^= seed >> 7;
                seed ^= seed << 17;
                record(Some(seed as i64));
            }
        }
        Some("allocations") => {
            let expect_after = env::args().nth(2).as_deref() == Some("after");
            for (n, maximum) in [
                (None, 1),
                (Some(0), 1),
                (Some(140), 1),
                (Some(-140), 1),
                (Some(1000), 2),
                (Some(-1000), 2),
                (Some(i64::MAX), 2),
                (Some(i64::MIN), 2),
            ] {
                let before = TOTAL.load(Relaxed);
                let result = black_box(formatting::exact(black_box(n)));
                let count = TOTAL.load(Relaxed) - before;
                println!("{n:?}\t{result}\t{count}");
                if expect_after {
                    assert_eq!(count, maximum, "caption allocation count for {n:?}");
                }
            }
        }
        _ => panic!("oracle / allocations before|after"),
    }
}
