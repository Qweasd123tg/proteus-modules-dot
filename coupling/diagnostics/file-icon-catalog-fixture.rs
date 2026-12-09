use std::{env, hint::black_box, time::Instant};
mod fmt_source {
    include!(env!("PROTEUS_FORMAT_RS"));
}

#[cfg(track)]
mod track {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
    static COUNT: AtomicUsize = AtomicUsize::new(0);
    struct Counter;
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self, l: Layout) -> *mut u8 {
            COUNT.fetch_add(1, Relaxed);
            unsafe { System.alloc(l) }
        }
        unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
            unsafe { System.dealloc(p, l) }
        }
        unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
            COUNT.fetch_add(1, Relaxed);
            unsafe { System.realloc(p, l, n) }
        }
    }
    #[global_allocator]
    static ALLOC: Counter = Counter;
    pub fn count() -> usize {
        COUNT.load(Relaxed)
    }
}

fn batch() -> Vec<String> {
    let mut paths = Vec::new();
    for ext in "rs py pyi js mjs cjs jsx ts mts cts tsx c h cc cpp cxx hpp hh hxx go java kt swift rb php lua zig css scss html htm vue svelte json jsonc jsonl toml yaml yml ini cfg conf env md markdown txt rst adoc sh bash zsh fish ps1 png jpg jpeg gif svg webp ico bmp zip tar gz xz bz2 7z zst csv tsv xlsx ods diff patch lock".split(' ').chain(["uncommon", "123", "", "😀", "Kt", "locK", "İ"]).into_iter() {
        paths.push(format!("src/source.{ext}"));
        paths.push(format!("папка/пример.{}", ext.to_ascii_uppercase()));
        let chars: Vec<_> = ext.chars().collect();
        for mask in 0..(1 << chars.len().min(12)) {
            let name: String = chars.iter().enumerate().map(|(i, c)| if (mask >> i) & 1 > 0 {c.to_ascii_uppercase()} else {*c}).collect();
            paths.push(format!("𝓉.dir/sub.old.{name}"));
        }
    }
    paths.extend(
        [
            "",
            "plain",
            "Cargo.lock",
            ".env",
            ".git",
            ".gitmodules.PY",
            "src/a.",
            "Makefile",
            "Dockerfile",
            "src/justfile",
            ".rs",
            "a..RS",
            "a/b.c/d",
            "a.Kt",
            "a.ＪＳ",
            "a.locK",
            "a.i\u{307}ni",
            "dir/.env.RS",
            ".gitignore",
        ]
        .map(str::to_owned),
    );
    paths
}

fn main() {
    let _ = (fmt_source::exact(Some(12)), fmt_source::tokens(Some(1900.)));
    match env::args().nth(1).as_deref() {
        Some("oracle") => {
            let paths = batch();
            for path in &paths {
                println!("{}\t{}", path, fmt_source::file_icon(path));
            }
            eprintln!("fixtures={}", paths.len());
        }
        #[cfg(track)]
        Some("count") => {
            let mut cases = vec![
                "src/file.rs",
                "src/file.RS",
                "src/foo.JSONL",
                "отчёт.md",
                "sheet.unusual",
                "src/file.xYz",
                "src/plain",
                "a.Kt",
                "a.locK",
            ];
            let long = format!("a.{}", "unknown".repeat(1000));
            cases.push(&long);
            for p in cases {
                let before = track::count();
                let icon = black_box(fmt_source::file_icon(black_box(p)));
                let n = track::count() - before;
                println!(
                    "{}: {n} ({icon})",
                    if p.len() > 100 {
                        "[long unknown ASCII]"
                    } else {
                        p
                    }
                );
            }
        }
        Some("time") => {
            let paths = [
                "src/main.rs",
                "src/lib.rs",
                "data/example.json",
                "a/main.tsx",
                "база/report.md",
                "a.txt",
                "doc.HTML",
                "old.zip",
                "a.bXt",
                "sheet.csv",
                "a.lock",
                "src/profile.Kt",
                "src/noext",
            ];
            let timer = Instant::now();
            let mut sum = 0;
            for _ in 0..50000 {
                for path in &paths {
                    sum += black_box(fmt_source::file_icon(black_box(path))).len();
                }
            }
            println!("{} {sum}", timer.elapsed().as_micros());
        }
        _ => panic!("oracle/count/time"),
    }
}
