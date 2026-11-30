from pathlib import Path
import sys, subprocess
root, rustc, *source_paths = sys.argv[1:]
root = Path(root)
header = r'''
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
struct Count;
static CALLS: AtomicUsize = AtomicUsize::new(0);
#[global_allocator] static ALLOCATOR: Count = Count;
unsafe impl GlobalAlloc for Count {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.alloc(layout) }
    }
    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.realloc(p, layout, size) }
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        unsafe { System.dealloc(p, layout) }
    }
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct WorkspaceEntry {
    name: String,
    path: String,
    kind: &'static str,
}
'''
body = r'''
fn main() {
    let rows: Vec<_> = (0..1000).map(|i| {
        let n = (i * 421) % 1000;
        let case = ["Item", "item", "Ю", "я", "İ"][n % 5];
        let name = format!("{case}{:03}", n / 25);
        WorkspaceEntry {name, path: format!("fixture/{n}"),
                        kind: if n % 4 == 0 {"directory"} else {"file"}}
    }).collect();
    let mut before = rows.clone();
    let mut after = rows;
    CALLS.store(0, Relaxed);
    stock(&mut before);
    let a = CALLS.load(Relaxed);
    CALLS.store(0, Relaxed);
    candidate(&mut after);
    let b = CALLS.load(Relaxed);
    assert_eq!(before, after);
    println!("identical rows: {}; alloc + realloc calls: {a} -> {b}", before.len());
}
'''
functions = []
for variant, path in zip(("stock", "candidate"), source_paths, strict=True):
    source = Path(path).read_text()
    i = source.index("    entries.sort_by")
    j = source.index("\n    ", source.index(");", i))
    functions.append(f"fn {variant}(entries: &mut [WorkspaceEntry]) {{\n{source[i:j]}\n}}\n")
src = root / "measure.rs"
exe = root / "measure"
src.write_text(header + "".join(functions) + body)
subprocess.run([rustc, "--edition=2024", "-C", "opt-level=3", str(src), "-o", str(exe)], check=True)
subprocess.run([str(exe)], check=True)
