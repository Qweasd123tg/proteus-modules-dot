use super::*;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
};

struct Alloc;
static TRACK: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);

fn record(bytes: usize) {
    if TRACK.load(Relaxed) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(bytes, Relaxed);
    }
}

unsafe impl GlobalAlloc for Alloc {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc(layout) }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc_zeroed(layout) }
    }

    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record(size);
        unsafe { System.realloc(p, layout, size) }
    }

    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        unsafe { System.dealloc(p, layout) }
    }
}

#[global_allocator]
static ALLOCATOR: Alloc = Alloc;

fn allocations<T>(label: &str, f: impl FnOnce() -> T) -> T {
    CALLS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    TRACK.store(true, Relaxed);
    let result = black_box(f());
    TRACK.store(false, Relaxed);
    println!("WORK {label} {} {}", CALLS.load(Relaxed), BYTES.load(Relaxed));
    result
}

fn baseline_decimal(val: f64) -> String {
    if val > 0.0 && val < 0.05 {
        "<0,1".into()
    } else {
        format!("{val:.1}").replace('.', ",")
    }
}

#[test]
fn decimal_differential() {
    let specials: [f64; 24] = [
        0., -0., 0.049, 0.05, 0.051, -0.049, -0.05, -0.051, 0.15, -0.15,
        12.5, 1e-308, -1e-308, 12345.67, 1e100, -1e100, f64::MAX, f64::MIN,
        f64::MIN_POSITIVE, f64::EPSILON, -f64::EPSILON, f64::NAN,
        f64::INFINITY, f64::NEG_INFINITY,
    ];
    let threshold_neighbours = (0.05_f64.to_bits() - 32..=0.05_f64.to_bits() + 32)
        .map(f64::from_bits);
    let signed_rounding = (-50_000..=50_000).map(|i| i as f64 / 20.0);
    let mut rng = 0xc0ffee_deadbeef_u64;
    let random_bits = (0..200_000).map(|_| {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        f64::from_bits(rng)
    });
    let mut count = 0;
    for value in specials.into_iter().chain(threshold_neighbours).chain(signed_rounding).chain(random_bits) {
        assert_eq!(decimal(value),baseline_decimal(value),"bits {:#018x}",value.to_bits());
        count += 1;
    }
    println!("DIFF {count} decimals");
}

#[test]
fn complete_popup_and_badge_wire() {
    let mut count = 0;
    for (provider, model) in [("P", "model"), ("Русский", "模型🤖"), ("", "A"), ("P", ""), (" \t", "  ")] {
        for tokens in [0, 1, 62, 240, u64::MAX] {
            for ms in [1, 49, 50, 51, 2000, 60_000, i64::MAX as u64] {
                let sample = Sample{
                    model: Model{provider:provider.into(),name:model.into()},
                    output:tokens,
                    elapsed_ms:ms,
                };
                let body = popup(Some(&sample),Some("ignored when a sample exists"));
                let face = badge_face(Some(&sample));
                let select = badge_lines(Some(&sample),None,true);
                let unfiltered = badge_lines(Some(&sample),None,false);
                assert_eq!(face["text"],format!("{} TPS",baseline_decimal(sample.rate())));
                assert_eq!(body["children"][1]["text"],face["text"]);
                assert_eq!(
                    body["children"][2]["rows"][2][1],
                    format!("{} с",baseline_decimal(ms as f64 / 1000.))
                );
                println!("WIRE {}",json!([body,face,select,unfiltered]));
                count += 1;
            }
        }
    }
    for status in [None,Some("Нет"),Some(""),Some("等待…")] {
        println!("WIRE {}",json!([popup(None,status),badge_face(None),badge_lines(None,status,false)]));
        count += 1;
    }
    println!("DIFF {count} widget bundles");
}

#[test]
fn report_allocations() {
    let sample=preview();
    assert_eq!(allocations("decimal ordinary",||decimal(black_box(12.5))),"12,5");
    assert_eq!(allocations("decimal tiny",||decimal(black_box(0.001))),"<0,1");
    assert_eq!(allocations("decimal nonfinite",||decimal(black_box(f64::INFINITY))),"inf");
    assert_eq!(allocations("decimal max",||decimal(black_box(f64::MAX))),baseline_decimal(f64::MAX));
    let _ = allocations("badge face", || badge_face(black_box(Some(&sample))));
    let _ = allocations("badge lines", || badge_lines(black_box(Some(&sample)), None, true));
    let _ = allocations("popup", || popup(black_box(Some(&sample)), None));
    let _ = allocations("popup empty", || popup(black_box(None), Some("загрузка")));
}
