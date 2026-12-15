// Test-only file. No renderer work; measures callback dispatch and Host lookups only.
use super::*;
use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box as bb,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};
static LIVE: AtomicUsize = AtomicUsize::new(0);
static ALLOCS: AtomicUsize = AtomicUsize::new(0);
static TOTAL: AtomicUsize = AtomicUsize::new(0);
struct Counter;
#[global_allocator]
static ALLOC: Counter = Counter;
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(l) };
        if !p.is_null() {
            LIVE.fetch_add(l.size(), Relaxed);
            TOTAL.fetch_add(l.size(), Relaxed);
            ALLOCS.fetch_add(1, Relaxed);
        }
        p
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size(), Relaxed);
        unsafe { System.dealloc(p, l) };
    }
}
#[derive(Default)]
struct Noop;
impl Extension for Noop {
    fn poll(&self) -> Option<Duration> {
        Some(Duration::from_secs(1))
    }
    fn render(&mut self, _: &mut Host, v: &str, s: Surface, a: Option<&str>) -> Result {
        bb((v, s, a));
        Ok(())
    }
}
fn fixture(n: usize, k: usize) -> (Host, instances::Instances<Noop>) {
    let mut h = Host::default();
    h.server = Some(Server {
        origin: "mock".into(),
        token: "".into(),
    });
    let mut e = instances::Instances::new(Noop);
    for j in 0..k {
        h.handle(&mut e, json!({"type":"session_snapshot","context":format!("ctx{j}"),"session_dir":format!("/s{j}"),"entries":[],"state":{}})).unwrap();
    }
    for i in 0..n {
        let j = i % k;
        let id = format!("editor:panel:{:05}", (79 * i) % n);
        h.handle(&mut e,json!({"type":"render","view":id,"surface":"panel","context":format!("ctx{j}"),"session_dir":format!("/s{j}"), "argument":"open"})).unwrap();
    }
    (h, e)
}
fn time(n: usize, k: usize, op: &str, iters: usize, mut f: impl FnMut()) {
    for _ in 0..10 {
        f()
    }
    let calls = ALLOCS.load(Relaxed);
    let bytes = TOTAL.load(Relaxed);
    let now = Instant::now();
    for _ in 0..iters {
        f();
    }
    let t = now.elapsed().as_nanos() as f64 / iters as f64;
    let calls = (ALLOCS.load(Relaxed) - calls) / iters;
    let bytes = (TOTAL.load(Relaxed) - bytes) / iters;
    println!("ROUTE,{n},{k},{op},{t:.2},{calls},{bytes}");
}
#[test]
fn bench() {
    for (n, k) in [
        (1, 1),
        (2, 1),
        (4, 1),
        (8, 1),
        (8, 4),
        (32, 1),
        (32, 4),
        (128, 1),
        (128, 4),
        (512, 1),
    ] {
        drop(fixture(n, k));
        let start = LIVE.load(Relaxed);
        let (mut h, mut e) = fixture(n, k);
        let retained = LIVE.load(Relaxed) - start;
        println!("ROUTE,{n},{k},retained,0,0,{retained}");
        let m = (48000 / n).max(250);
        time(n, k, "poll", m, || {
            bb(bb(&h).poll(bb(&e)));
        });
        time(n, k, "first", m, || {
            bb(bb(&h).has_session_view(|s, _| s == Surface::Panel));
        });
        time(n, k, "miss", m, || {
            bb(bb(&h).has_session_view(|s, _| s == Surface::Document));
        });
        time(n, k, "render", m / 3, || {
            bb(&mut h).render_all(bb(&mut e));
        });
        time(n, k, "tick", m / 3, || {
            bb(&mut h).render_poll_ready(bb(&mut e));
        });
        time(n, k, "open", m / 15, || drop(bb(fixture(n, k))));
    }
}
