use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell, hint::black_box, sync::{Mutex, RwLock}, sync::atomic::{AtomicUsize, Ordering}};
struct Surfaces { badge: Option<()> }
struct Manifest { surfaces: Surfaces }
struct Installed { name: String, manifest: Manifest }
impl Installed {
    fn id(&'static self) -> &'static str {
        COUNT.with(|c| if let Some(mut stats) = c.get() { stats.ids += 1; c.set(Some(stats)); });
        self.name.as_str()
    }
}
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
struct Stats { allocs: usize, bytes: usize, ids: usize }
thread_local! { static COUNT: Cell<Option<Stats>> = const { Cell::new(None) }; }
static SCANS: AtomicUsize = AtomicUsize::new(0);
static TEST_LOCK: Mutex<()> = Mutex::new(());
struct Probe;
fn count(size: usize) {
    COUNT.with(|c| if let Some(mut stats) = c.get() { stats.allocs += 1; stats.bytes += size; c.set(Some(stats)); });
}
unsafe impl GlobalAlloc for Probe {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 { count(layout.size()); unsafe { System.alloc(layout) } }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) { unsafe { System.dealloc(ptr, layout) } }
    unsafe fn realloc(&self, ptr: *mut u8, old: Layout, size: usize) -> *mut u8 { count(size); unsafe { System.realloc(ptr, old, size) } }
}
#[global_allocator] static GLOBAL: Probe = Probe;
fn measure<T>(f: impl FnOnce() -> T) -> (T, Stats) {
    COUNT.set(Some(Stats::default()));
    let result = black_box(f());
    (result, COUNT.replace(None).unwrap())
}
fn entry(name: String, badge: bool) -> &'static Installed {
    Box::leak(Box::new(Installed {name, manifest: Manifest { surfaces: Surfaces { badge: badge.then_some(()) } } }))
}
include!("exact.rs");

#[test]
fn exact_order_first_badge_and_identity_in_every_catalog() {
    let _lock = TEST_LOCK.lock().unwrap();
    let mut all = Vec::new();
    for id in ["a", "b", " русский ", "🚀", ""] {
        for badge in [false, true, true] {
            all.push(entry(id.into(), badge));
        }
    }
    let mut rng = 15483_u64;
    let mut random = || { rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1); (rng >> 32) as usize };
    let keys = [None, Some(""), Some("a"), Some("badger:a"), Some("badge:"), Some("badge:a"), Some("badge:b"), Some("badge: русский "), Some("badge:🚀"), Some("badge:missing")];
    let mut cases = 0;
    for i in 0..5000 {
        let n = if i == 0 { 0 } else { random() % 64 };
        let cat: Vec<_> = (0..n).map(|_| all[random() % all.len()]).collect();
        a::install(cat.clone());
        let expected = cat.clone();
        b::install(cat);
        for snapshot in [a::catalog(), b::catalog()] {
            assert_eq!(snapshot.len(), expected.len());
            for (old, new) in expected.iter().zip(snapshot) { assert!(std::ptr::eq(*old, new)); }
        }
        let old = a::ids();
        let new = b::ids();
        assert_eq!(old, new);
        for (expected, got) in old.iter().zip(&new) { assert!(std::ptr::eq(*expected, *got)); }
        for key in keys {
            let expected = a::dragged(key);
            let got = b::dragged(key);
            assert_eq!(expected, got);
            if let Some((expected, got)) = expected.zip(got) { assert!(std::ptr::eq(expected, got)); }
            cases += 1;
        }
    }
    assert_eq!(SCANS.load(Ordering::Relaxed), 0);
    println!("{cases} drag projections, plus 5,000 ordered badge vectors, exact result and borrowed pointer identity");
}

#[test]
fn warmed_drag_lookup_no_catalog_or_badge_vector() {
    let _lock = TEST_LOCK.lock().unwrap();
    let cat: Vec<_> = (0..512).map(|n| entry(format!("ext-{n:03}"), n % 2 == 0)).collect();
    a::install(cat.clone());
    b::install(cat);
    for (key, after) in [("badge:ext-008", 5), ("badge:ext-510", 256), ("badge:absent",256)] {
        let (old, b4) = measure(|| a::dragged(black_box(Some(key))));
        let (new, af) = measure(|| b::dragged(black_box(Some(key))));
        assert_eq!(old, new);
        assert_eq!(b4.ids, 256);
        assert!(b4.allocs >= 2);
        assert_eq!(af, Stats { allocs: 0, bytes: 0, ids: after });
        println!("{key}: {b4:?} -> {af:?}");
    }
    for key in [None, Some("other:id")] {
        assert_eq!(measure(|| a::dragged(black_box(key))), (None, Stats::default()));
        assert_eq!(measure(|| b::dragged(black_box(key))), (None, Stats::default()));
    }
    assert_eq!(SCANS.load(Ordering::Relaxed), 0);
}
