//! Isolated find_files producer/metadata/serialization phase fixture.
//! Source-linked: compile only in a disposable exact Modules 1e0 checkout,
//! using its pinned proteus_contracts and serde_json dependencies. No rg
//! subprocess, filesystem path resolution, JSON decode, or GUI timing.
#![allow(dead_code)]
use proteus_contracts::tool_support::{
    ToolCallDto, err_result, ok_result, optional_positive_usize, optional_string_array,
    required_string,
};
use serde_json::{Value, json};
use std::{hint::black_box, path::Path, process::Command, time::Instant};

const DEFAULT_MAX_RESULTS: usize = 100;
const MAX_MAX_RESULTS: usize = 1_000;

// Validate precisely the existing optional string-array contract without
// allocating another vector of already-owned strings.
fn validated_exclusions<'a>(args: &'a Value, tool_name: &str) -> Result<&'a [Value], String> {
    let Some(value) = args.get("exclude") else {
        return Ok(&[]);
    };
    let Some(values) = value.as_array() else {
        return Err(format!("tool '{tool_name}' requires array arg 'exclude'"));
    };
    for value in values {
        if !value.is_string() {
            return Err(format!(
                "tool '{tool_name}' requires array arg 'exclude' to contain only strings"
            ));
        }
    }
    Ok(values)
}

fn find_command(base: &Path, root_relative: &str, pattern: &str, exclude: &[Value]) -> Command {
    let mut command = Command::new("rg");
    command
        .current_dir(base)
        .arg("--files")
        .arg("--glob")
        .arg(pattern);
    for value in exclude {
        let pattern = value.as_str().expect("validated exclude");
        command.arg("--glob").arg(format!("!{pattern}"));
    }
    command
        .arg("--")
        .arg(root_relative)
        .stdin(std::process::Stdio::null());
    command
}

fn take_metadata_arguments(mut args: Value) -> (Value, Value) {
    let pattern = args
        .get_mut("pattern")
        .map(Value::take)
        .expect("validated pattern");
    let exclude = args
        .get_mut("exclude")
        .map(Value::take)
        .unwrap_or_else(|| Value::Array(Vec::new()));
    (pattern, exclude)
}

fn find_metadata(
    pattern: Value,
    root: &Path,
    exclude: Value,
    match_count: usize,
    max_results: usize,
    byte_limited: bool,
) -> Value {
    // Same insertion order as the previous json! object, including builds
    // with serde_json's preserve_order feature. Both large fields move.
    let mut metadata = Value::Object(serde_json::Map::from_iter([
        ("pattern".to_owned(), pattern),
        ("path".to_owned(), Value::String(root.display().to_string())),
        ("exclude".to_owned(), exclude),
        ("match_count".to_owned(), Value::from(match_count)),
        ("max_results".to_owned(), Value::from(max_results)),
        (
            "truncated".to_owned(),
            Value::Bool(byte_limited || match_count >= max_results),
        ),
    ]));
    if byte_limited {
        metadata["truncation_reason"] = json!("output_budget");
    }
    metadata
}


fn before(call: ToolCallDto, root: &Path, output: String, count: usize, limited: bool) -> String {
    let pattern = match required_string(&call.args, "pattern", &call.name) {
        Ok(p) => p.to_owned(),
        Err(e) => return err_result(&call.id, &call.name, e).unwrap(),
    };
    let max_results = match optional_positive_usize(&call.args, "max_results", &call.name) {
        Ok(value) => value.unwrap_or(DEFAULT_MAX_RESULTS).min(MAX_MAX_RESULTS),
        Err(e) => return err_result(&call.id, &call.name, e).unwrap(),
    };
    let exclude = match optional_string_array(&call.args, "exclude", &call.name) {
        Ok(value) => value,
        Err(e) => return err_result(&call.id, &call.name, e).unwrap(),
    };
    let mut command = Command::new("rg");
    command
        .current_dir(root)
        .arg("--files")
        .arg("--glob")
        .arg(&pattern);
    for pattern in &exclude {
        command.arg("--glob").arg(format!("!{pattern}"));
    }
    command
        .arg("--")
        .arg(".")
        .stdin(std::process::Stdio::null());
    black_box(&command);
    drop(command); // Command drop timed; actual child/capture absent.
    let mut metadata = json!({
        "pattern": pattern,
        "path": root.display().to_string(),
        "exclude": exclude,
        "match_count": count,
        "max_results": max_results,
        "truncated": limited || count >= max_results,
    });
    if limited {
        metadata["truncation_reason"] = json!("output_budget");
    }
    ok_result(&call.id, &call.name, output, metadata).unwrap()
}

fn after(mut call: ToolCallDto, root: &Path, output: String, count: usize, limited: bool) -> String {
    let pattern = match required_string(&call.args, "pattern", &call.name) {
        Ok(p) => p,
        Err(e) => return err_result(&call.id, &call.name, e).unwrap(),
    };
    let max_results = match optional_positive_usize(&call.args, "max_results", &call.name) {
        Ok(value) => value.unwrap_or(DEFAULT_MAX_RESULTS).min(MAX_MAX_RESULTS),
        Err(e) => return err_result(&call.id, &call.name, e).unwrap(),
    };
    let exclude = match validated_exclusions(&call.args, &call.name) {
        Ok(value) => value,
        Err(e) => return err_result(&call.id, &call.name, e).unwrap(),
    };
    let command = find_command(root, ".", pattern, exclude);
    let (pattern, exclude) = take_metadata_arguments(std::mem::take(&mut call.args));
    black_box(&command);
    drop(command);
    let metadata = find_metadata(pattern, root, exclude, count, max_results, limited);
    ok_result(&call.id, &call.name, output, metadata).unwrap()
}

struct Scenario {
    name: &'static str,
    args: Value,
    output: String,
    count: usize,
    limited: bool,
    repeats: usize,
}
impl Scenario {
    fn input(&self) -> (ToolCallDto, String) {
        (
            ToolCallDto {
                id: "call-find".to_owned(),
                name: "find_files".to_owned(),
                args: self.args.clone(),
            },
            self.output.clone(),
        )
    }

    fn run(&self, b: bool, (call, output): (ToolCallDto, String)) -> String {
        let root = Path::new("/fixture/workspace");
        if b {
            after(call, root, output, self.count, self.limited)
        } else {
            before(call, root, output, self.count, self.limited)
        }
    }
}

fn scenarios() -> Vec<Scenario> {
    let exclusions = |n: usize| -> Vec<String> {
        let tail = "x".repeat(116);
        (0..n)
            .map(|i| {
                if i == 0 {
                    "drop.rs".to_owned()
                } else {
                    format!("unused-{i:04}-{tail}")
                }
            })
            .collect()
    };
    let args = |n| json!({"pattern":"*.rs","exclude":exclusions(n)});
    let scenario = |name, args, repeats| Scenario {
        name,
        args,
        output: "keep.rs".to_owned(),
        count: 1,
        limited: false,
        repeats,
    };
    let mut wide_bad = json!(exclusions(4000));
    wide_bad.as_array_mut().unwrap().push(Value::Null);
    vec![
        scenario("missing", json!({"pattern":"keep.rs"}), 50_000),
        scenario("empty", args(0), 50_000),
        scenario("one", args(1), 40_000),
        scenario("eight", args(8), 20_000),
        scenario("wide128", args(128), 2_000),
        scenario("wide500-codemode", args(500), 256),
        scenario("wide4000", args(4000), 64),
        scenario("bad-wide4000", json!({"pattern":"*.rs","exclude":wide_bad}), 64),
        scenario("bad-array", json!({"pattern":"*.rs","exclude":null}), 50_000),
        scenario("bad-max-first", json!({"pattern":"*.rs","max_results":0,"exclude":null}), 50_000),
        scenario("missing-pattern-first", json!({"exclude":null}), 50_000),
        scenario("escaped", json!({"pattern":"é\".rs","exclude":["quote\"🦀","x\\y","x\\y",""]}), 20_000),
        Scenario {
            name: "wide500-codemode-large-output-control",
            args: json!({"pattern":"*.rs","exclude":exclusions(500),"max_results":1000}),
            output: (0..1000)
                .map(|i| format!("src/{}-{i:04}.rs", "x".repeat(180)))
                .collect::<Vec<_>>()
                .join("\n"),
            count: 1000,
            limited: false,
            repeats: 128,
        },
        Scenario {
            name: "wide4000-nohit",
            args: json!({"pattern":"absent.rs","exclude":exclusions(4000)}),
            output: "(no matches)".to_owned(),
            count: 0,
            limited: false,
            repeats: 64,
        },
        Scenario {
            name: "wide4000-large-output-control",
            args: json!({"pattern":"*.rs","exclude":exclusions(4000),"max_results":1000}),
            output: (0..1000)
                .map(|i| format!("src/{}-{i:04}.rs", "x".repeat(116)))
                .collect::<Vec<_>>()
                .join("\n"),
            count: 1000,
            limited: false,
            repeats: 64,
        },
    ]
}

fn parity(s: &Scenario) {
    let a = s.run(false, s.input());
    let b = s.run(true, s.input());
    assert_eq!(a, b, "{}", s.name);
    println!("parity {} reply_bytes={}", s.name, a.len());
}

// Harness-only Linux x86_64 clock ABI; no production unsafe or new pins.
// ThreadCPUTime avoids schedstat accounting quantization in short batches.
#[cfg(not(all(target_os = "linux", target_arch = "x86_64", target_pointer_width = "64")))]
compile_error!("phase timing requires x86_64 Linux");
#[repr(C)]
struct ThreadTimespec { sec: i64, nsec: i64 }
unsafe extern "C" { fn clock_gettime(clockid: i32, tp: *mut ThreadTimespec) -> i32; }
fn cpu_ns() -> u64 {
    // Linux CLOCK_THREAD_CPUTIME_ID = 3.
    let mut t = ThreadTimespec { sec: 0, nsec: 0 };
    assert_eq!(unsafe { clock_gettime(3, &mut t) }, 0);
    assert!(t.sec >= 0 && (0..1_000_000_000).contains(&t.nsec));
    (t.sec as u64)*1_000_000_000 + t.nsec as u64
}

fn sample(s: &Scenario, b: bool) -> (f64, f64) {
    // Identical admitted owners prepared outside clocks, at most ~32 MiB
    // per clone batch using a conservative serialized input-size estimate.
    let estimate = serde_json::to_string(&s.args).unwrap().len().saturating_mul(3)
        .saturating_add(s.output.len()).saturating_add(4096);
    let cap = (32 * 1024 * 1024 / estimate).max(1);
    let mut remaining = s.repeats;
    let mut wall = 0u128;
    let mut cpu = 0u64;
    while remaining != 0 {
        let n = remaining.min(cap);
        let inputs: Vec<_> = (0..n).map(|_| s.input()).collect();
        let c = cpu_ns();
        let w = Instant::now();
        for input in inputs {
            black_box(s.run(b, black_box(input)));
        }
        wall += w.elapsed().as_nanos();
        cpu += cpu_ns() - c;
        remaining -= n;
    }
    (cpu as f64 / s.repeats as f64, wall as f64 / s.repeats as f64)
}

#[cfg(counted)]
mod alloc_count {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
    pub struct Counter;
    #[global_allocator]
    static ALLOCATOR: Counter = Counter;
    static LIVE: AtomicU64 = AtomicU64::new(0);
    static PEAK: AtomicU64 = AtomicU64::new(0);
    static CALLS: AtomicU64 = AtomicU64::new(0);
    static BYTES: AtomicU64 = AtomicU64::new(0);
    static FREE: AtomicU64 = AtomicU64::new(0);
    fn allocated(n: usize) {
        CALLS.fetch_add(1, Relaxed);
        BYTES.fetch_add(n as u64, Relaxed);
        let now = LIVE.fetch_add(n as u64, Relaxed) + n as u64;
        PEAK.fetch_max(now, Relaxed);
    }
    fn freed(n: usize) {
        FREE.fetch_add(n as u64, Relaxed);
        LIVE.fetch_sub(n as u64, Relaxed);
    }
    // Harness-only allocator instrumentation; product patch has no unsafe code.
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self, l: Layout) -> *mut u8 {
            let p = unsafe { System.alloc(l) };
            if !p.is_null() { allocated(l.size()); }
            p
        }
        unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
            let p = unsafe { System.alloc_zeroed(l) };
            if !p.is_null() { allocated(l.size()); }
            p
        }
        unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
            freed(l.size());
            unsafe { System.dealloc(p, l) }
        }
        unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
            let out = unsafe { System.realloc(p, l, n) };
            if !out.is_null() {
                freed(l.size());
                allocated(n);
            }
            out
        }
    }
    pub fn begin() -> u64 {
        let base = LIVE.load(Relaxed);
        PEAK.store(base, Relaxed);
        CALLS.store(0, Relaxed);
        BYTES.store(0, Relaxed);
        FREE.store(0, Relaxed);
        base
    }
    pub fn snapshot() -> [u64; 5] {
        [CALLS.load(Relaxed), BYTES.load(Relaxed), FREE.load(Relaxed),
         LIVE.load(Relaxed), PEAK.load(Relaxed)]
    }
}

fn main() {
    let mut cli = std::env::args().skip(1);
    let mode = cli.next().expect("parity | time | count");
    let selected = cli.next().unwrap_or_else(|| "all".to_owned());
    let all = scenarios();
    let code = all.iter().find(|s| s.name == "wide500-codemode").unwrap();
    assert_eq!(code.args.to_string().len(),65_409);
    let large = all.iter().find(|s| s.name == "wide500-codemode-large-output-control").unwrap();
    assert!(large.args.to_string().len() <= 64*1024);
    assert!(large.output.len() > 174_000 && large.output.len() < 200_000);
    let direct = all.iter().find(|s| s.name == "wide4000").unwrap();
    assert_eq!(direct.args.to_string().len(),523_909);
    let selected: Vec<_> = all.iter().filter(|s| selected == "all" || selected == s.name).collect();
    assert!(!selected.is_empty());
    match mode.as_str() {
        "parity" => {
            for s in selected { parity(s); }
        }
        "time" => {
            assert!(!cfg!(counted));
            for s in selected {
                parity(s);
                let _ = sample(s, false);
                let _ = sample(s, true);
                for t in 0..9 {
                    let order = match t % 3 {
                        0 => [("A1", false), ("A2", false), ("B", true)],
                        1 => [("A2", false), ("B", true), ("A1", false)],
                        _ => [("B", true), ("A1", false), ("A2", false)],
                    };
                    for (arm, b) in order {
                        let (c, w) = sample(s, b);
                        println!("time {} {} {} repeats={} cpu_ns={:.3} wall_ns={:.3}",
                                 s.name, t, arm, s.repeats, c, w);
                    }
                }
            }
        }
        "count" => {
            #[cfg(not(counted))]
            panic!("counting ELF required");
            #[cfg(counted)]
            {
                let b = match cli.next().as_deref() {
                    Some("A") => false,
                    Some("B") => true,
                    _ => panic!("select A or B"),
                };
                assert_eq!(selected.len(), 1);
                let s = selected[0];
                let input = s.input();
                let base = alloc_count::begin();
                let reply = black_box(s.run(b, black_box(input)));
                let live = alloc_count::snapshot();
                drop(reply);
                let end = alloc_count::snapshot();
                println!("count {} variant={} baseline={} retained={:?} after_drop={:?}",
                         s.name, if b {"B"} else {"A"}, base, live, end);
            }
        }
        _ => panic!("mode"),
    }
}
