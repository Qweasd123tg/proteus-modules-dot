use std::{
    alloc::{GlobalAlloc, Layout, System},
    env,
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};
#[allow(dead_code)]
#[path = "packages/files/src/paths.rs"]
mod paths;

static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
struct Counter;
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(layout.size(), Relaxed);
        unsafe { System.alloc(layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(size, Relaxed);
        unsafe { System.realloc(ptr, layout, size) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}
#[global_allocator]
static COUNTER: Counter = Counter;

fn oracle() {
    let prefixes = [
        "",
        "/",
        "///",
        "cwd",
        "/work/",
        "//work//",
        " D:/repo  ",
        "/workspace/папка/雪/",
        "relative.//",
        "/name.with.dots/",
        "/folder with spaces///",
    ];
    let names = [
        "",
        "a",
        "src/main.rs",
        "markdown/план.md",
        "/already/slash",
        "dir//entry/",
        " X /é.rb ",
        "🚀.txt",
        "control\r\n.html",
        "con\\file",
    ];
    for cwd in prefixes {
        for path in names {
            let absolute = paths::absolute(cwd, path);
            println!("{cwd:?}\t{path:?}\t{absolute:?}");
            for amount in [1, 8, 9, 15, 16, 17, 63, 64, 65] {
                let segment = format!("{cwd}{}", "z".repeat(amount));
                let absolute = paths::absolute(&segment, path);
                println!("{segment:?}\t{path:?}\t{absolute:?}");
            }
        }
    }
}

fn counts() {
    let verify = env::args().nth(2).as_deref() == Some("after");
    for (name, cwd, path) in [
        ("synthetic-root", "/", ""),
        ("root-file", "/", "r.rs"),
        (
            "normal-repo-row",
            "/workspace/monorepo",
            "packages/files/src/row.rs",
        ),
        ("unicode", "/workspace/папка/", "доки/雪/readme.md"),
        ("already-root-hint", "/workspace/monorepo/", ""),
        (
            "deep",
            "/workspace/repo/checkout/worktree/session-level/subrepo/",
            "nested/path/staged/content/normal-file.rs",
        ),
    ] {
        let calls = CALLS.load(Relaxed);
        let bytes = BYTES.load(Relaxed);
        let value = black_box(paths::absolute(black_box(cwd), black_box(path)));
        let num = CALLS.load(Relaxed) - calls;
        let requested = BYTES.load(Relaxed) - bytes;
        println!("{name}: {num} {requested}");
        if verify {
            assert_eq!(num, 1, "single allocation: {name}");
            assert_eq!(requested, value.len(), "exact reservation: {name}");
            assert_eq!(
                value.capacity(),
                value.len(),
                "no leftover capacity: {name}"
            );
        }
    }
}
fn main() {
    match env::args().nth(1).as_deref() {
        Some("oracle") => oracle(),
        Some("counts") => counts(),
        _ => panic!("oracle or counts before|after"),
    }
}
