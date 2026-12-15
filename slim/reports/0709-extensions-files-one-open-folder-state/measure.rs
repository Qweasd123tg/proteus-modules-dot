// Local storage cost and a collapse/reveal microbenchmark. No worktree scans.
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::hint::black_box;
use std::time::Instant;

use proteus_extension::HttpPending;

mod paths;
mod tree;

struct Counter;
static LIVE: AtomicUsize = AtomicUsize::new(0);
#[global_allocator]
static ALLOC: Counter = Counter;
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let ptr = unsafe { System.alloc(layout) };
        if !ptr.is_null() { LIVE.fetch_add(layout.size(), Relaxed); }
        ptr
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        let next = unsafe { System.realloc(ptr, layout, new_size) };
        if !next.is_null() {
            LIVE.fetch_sub(layout.size(), Relaxed);
            LIVE.fetch_add(new_size, Relaxed);
        }
        next
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout); }
        LIVE.fetch_sub(layout.size(), Relaxed);
    }
}

fn memory(open: usize, pending: usize) -> usize {
    let before = LIVE.load(Relaxed);
    let mut tree = tree::Project::default();
    for i in 0..open {
        tree.reveal(&format!("folder-{i:06}/file"));
    }
    for i in 0..pending {
        let path = format!("folder-{i:06}");
        tree.expand(&path, &mut |_| Err(HttpPending.into()));
    }
    black_box(&tree);
    LIVE.load(Relaxed) - before
}

fn repeated(n: usize) -> u128 {
    let mut tree = tree::Project::default();
    for i in 0..n {
        tree.reveal(&format!("folder-{i:06}/file"));
    }
    let mut samples = [0u128; 11];
    let operations = if n <= 1024 { 8192 } else { 1024 };
    for sample in &mut samples {
        let before = Instant::now();
        for _ in 0..operations {
            tree.reveal(black_box("folder-000000/file"));
            tree.collapse(black_box("folder-000000"));
        }
        *sample = before.elapsed().as_nanos() / operations;
    }
    black_box(&tree);
    samples.sort_unstable();
    samples[5]
}


fn render(open: usize) -> u128 {
    let mut tree = tree::Project::default();
    let entries = (0..open).map(|i| {
        let folder = format!("folder-{i:06}");
        tree.reveal(&format!("{folder}/file"));
        proteus_extension::json!({"path": &folder, "name": &folder, "kind": "directory"})
    }).collect::<Vec<_>>();
    let json = proteus_extension::json!({"entries": entries,"workspace_path":"/fixture"});
    let mut frames = 0;
    tree.visit_lines(|_| "fixture".into(), &mut |path| {
        if path.is_empty() { Ok(tree::Listing::parse(&json)) }
        else { Ok(tree::Listing::default()) }
    }, |line| { black_box(line); frames += 1; }).unwrap();
    assert_eq!(frames, open + 1);
    let mut samples = [0u128; 11];
    let reps = if open < 16_384 { 256 } else { 32 };
    for sample in &mut samples {
        let before = Instant::now();
        for _ in 0..reps {
            tree.visit_lines(|_| "fixture".into(),
                &mut |_| panic!("warm complete fixture must not read"),
                |line| { black_box(line); }).unwrap();
        }
        *sample = before.elapsed().as_nanos() / reps;
    }
    samples.sort_unstable();
    samples[5]
}

fn main() {
    println!("project struct {} bytes", std::mem::size_of::<tree::Project>());
    for (open, pending) in [(8,0),(8,8),(128,0),(128,8),(1_024,0),(1_024,128)] {
        println!("live {open} {pending} {}", memory(open,pending));
    }
    for open in [8,128,1_024,16_384] {
        println!("time {open} {}", repeated(open));
        println!("warm {open} {}", render(open));
    }
}
