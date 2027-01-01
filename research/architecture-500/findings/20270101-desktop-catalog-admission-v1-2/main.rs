#![allow(dead_code)]
// Exact local catalog admission and full published read, not Git transport,
// package installation, Desktop startup or real filesystem/device timing.
mod old;
mod new;

use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    hint::black_box,
    path::{Component, Path, PathBuf},
    time::Instant,
};

const INDEX: &str = "proteus-catalog.json";
const EXAMPLE: &[u8] = include_bytes!("indices/example.json");
const MODULES: &[u8] = include_bytes!("indices/modules.json");
const EXTENSIONS: &[u8] = include_bytes!("indices/extensions.json");

#[derive(Debug, PartialEq, Eq)]
struct CategoryShape { id: String, title: String }
#[derive(Debug, PartialEq, Eq)]
struct SourceShape {
    path: PathBuf, build: Vec<String>, artifact: Option<PathBuf>, requirements: Vec<String>,
}
#[derive(Debug, PartialEq, Eq)]
struct EntryShape {
    id: String, kind: &'static str, title: String, description: String, category: String,
    version: String, path: PathBuf, source: Option<SourceShape>,
}
#[derive(Debug, PartialEq, Eq)]
struct Snapshot {
    root: PathBuf, revision: Option<String>, title: String, categories: Vec<CategoryShape>,
    entries: Vec<EntryShape>, entry_problems: Vec<String>, duplicate_problems: Vec<String>,
}

#[derive(Clone, Copy, Debug)]
enum Expected { Valid { entries: usize, problems: usize }, Fatal }
struct Plan {
    dirs: BTreeSet<PathBuf>,
    files: BTreeMap<PathBuf, Vec<u8>>,
    trees: BTreeMap<String, String>,
    expected: Expected,
}

fn relative(path: &Path) -> PathBuf {
    let mut result = PathBuf::new();
    for part in path.components() {
        match part {
            Component::Normal(name) => {
                assert_ne!(name, ".git");
                result.push(name);
            }
            Component::CurDir => {}
            _ => panic!("non-relative fixture path"),
        }
    }
    result
}

impl Plan {
    fn new(expected: Expected) -> Self {
        Self { dirs: BTreeSet::new(), files: BTreeMap::new(), trees: BTreeMap::new(), expected }
    }
    fn dir(&mut self, path: impl AsRef<Path>) {
        let path = relative(path.as_ref());
        for parent in path.ancestors().filter(|p| !p.as_os_str().is_empty()) {
            assert!(!self.files.contains_key(parent));
            self.dirs.insert(parent.to_owned());
        }
    }
    fn file(&mut self, path: impl AsRef<Path>, bytes: impl Into<Vec<u8>>) {
        let path = relative(path.as_ref());
        assert!(!path.as_os_str().is_empty() && !self.dirs.contains(&path));
        self.dir(path.parent().unwrap());
        assert!(self.files.insert(path, bytes.into()).is_none());
    }
    fn index(&mut self, bytes: impl Into<Vec<u8>>) {
        self.file(INDEX, bytes);
    }
    fn create(&self, root: &Path) {
        fs::create_dir(root).unwrap();
        for side in ["staging", "published"] {
            let dir = root.join(side);
            fs::create_dir(&dir).unwrap();
            for path in &self.dirs {
                fs::create_dir_all(dir.join(path)).unwrap();
            }
            for (path, bytes) in &self.files {
                fs::write(dir.join(path), bytes).unwrap();
            }
        }
        self.verify(root);
    }
    fn verify(&self, root: &Path) {
        assert!(root.symlink_metadata().unwrap().is_dir());
        let names = fs::read_dir(root).unwrap()
            .map(|e| e.unwrap().file_name()).collect::<BTreeSet<_>>();
        assert_eq!(names, ["staging", "published"].into_iter().map(std::ffi::OsString::from).collect::<BTreeSet<_>>());
        fn walk(root: &Path, dir: &Path, dirs: &mut BTreeSet<PathBuf>, files: &mut BTreeSet<PathBuf>) {
            for entry in fs::read_dir(root.join(dir)).unwrap() {
                let entry = entry.unwrap();
                let path = dir.join(entry.file_name());
                let metadata = fs::symlink_metadata(entry.path()).unwrap();
                if metadata.is_dir() {
                    assert!(dirs.insert(path.clone()));
                    walk(root, &path, dirs, files);
                } else {
                    assert!(metadata.is_file() && files.insert(path));
                }
            }
        }
        for side in ["staging", "published"] {
            let dir = root.join(side);
            assert!(dir.symlink_metadata().unwrap().is_dir());
            let mut dirs = BTreeSet::new();
            let mut files = BTreeSet::new();
            walk(&dir, Path::new(""), &mut dirs, &mut files);
            assert_eq!(dirs, self.dirs);
            assert_eq!(files, self.files.keys().cloned().collect::<BTreeSet<_>>());
            for (path, expected) in &self.files {
                assert_eq!(fs::read(dir.join(path)).unwrap(), *expected);
            }
        }
    }
}

fn valid(entries: usize) -> Expected { Expected::Valid { entries, problems: 0 } }

fn official(wire: &[u8], n: usize) -> Plan {
    let mut p = Plan::new(valid(n));
    let index: Value = serde_json::from_slice(wire).unwrap();
    let entries = index["entries"].as_array().unwrap();
    assert_eq!(entries.len(), n);
    for e in entries {
        let path = Path::new(e["path"].as_str().unwrap());
        p.dir(path);
        if let Some(source) = e.get("source").filter(|v| !v.is_null()) {
            p.dir(source["path"].as_str().unwrap());
        } else if e["kind"] == "process_module" {
            p.dir(path.join("share/modules").join(e["id"].as_str().unwrap()));
        }
    }
    p.index(wire);
    p
}

fn index(entries: Vec<Value>) -> Vec<u8> {
    serde_json::to_vec(&json!({
        "format": 1,
        "title": "Synthetic catalog",
        "categories": [{"id":"skills","title":"Skills"}],
        "entries": entries,
    })).unwrap()
}

fn skill(i: usize, description: &str) -> Value {
    let id = format!("skill-{i:06}");
    json!({"id":id, "kind":"skill", "title":format!("Skill {i}"),
        "description":description, "category":"skills","version":"1.0",
        "path":format!("packages/skill-{i:06}")})
}

fn skills(n: usize, description: &str, broken: bool) -> Plan {
    let good = if broken { (n+3)/4 } else { n };
    let mut p = Plan::new(Expected::Valid { entries: good, problems: n-good });
    let mut entries = Vec::with_capacity(n);
    for i in 0..n {
        let mut entry=skill(i, description);
        if broken {
            match i%4 {
                0 => p.dir(format!("packages/skill-{i:06}")),
                1 => entry=Value::Null,
                2 => {} // missing directory
                _ => { entry["category"]=json!("absent"); }
            }
        } else {
            p.dir(format!("packages/skill-{i:06}"));
        }
        entries.push(entry);
    }
    p.index(index(entries));
    p
}

fn plan(scenario: &str) -> Plan {
    match scenario {
        "example" => official(EXAMPLE, 4),
        "modules" => official(MODULES, 22),
        "extensions" => official(EXTENSIONS, 13),
        "empty" => skills(0, "", false),
        "one" => skills(1, "", false),
        "four" => skills(4, "", false),
        "small32" => skills(32, "", false),
        "custom256" => skills(256, &"x".repeat(512), false),
        "custom1024" => skills(1024, &"x".repeat(512), false),
        "custom4096" => skills(4096, &"x".repeat(512), false),
        "escaped1024" => skills(1024, &"雪\u{0001}\\\"\n".repeat(64), false),
        "bad1024" => skills(1024, &"x".repeat(512), true),
        "duplicates" => {
            let mut p=Plan::new(Expected::Valid{entries:1,problems:1});
            p.dir("packages/good");
            p.index(br#"{"format":1,"title":"Duplicate test","categories":[{"id":"skills","title":"Skills"}],"entries":[{"id":"wrong","id":"good","kind":"skill","title":"Good","category":"skills","version":"1","path":"packages/good"},{"id":"dup","kind":"skill","title":"Dup","category":"skills","version":"1","path":"packages/good"},{"id":"dup","kind":"skill","title":"Dup","category":"skills","version":"1","path":"packages/good"}]}"#.to_vec());
            p
        }
        "bad-source" => {
            let mut p=Plan::new(Expected::Valid{entries:1,problems:4});
            p.dir("packages/good");
            let entries=vec![
                json!({"id":"good","kind":"skill","title":"Good","category":"skills","version":"1","path":"packages/good"}),
                json!({"id":"bad-build","kind":"skill","title":"Bad","category":"skills","version":"1","path":"packages/good","source":{"path":".","build":[]}}),
                json!({"id":"bad-workspace","kind":"skill","title":"Bad","category":"skills","version":"1","path":"packages/good","source":{"path":"missing","build":["build"]}}),
                json!({"id":"bad-artifact","kind":"skill","title":"Bad","category":"skills","version":"1","path":"packages/good","source":{"path":".","build":["build"],"artifact":"wrong.txt"}}),
                json!({"id":"escape","kind":"skill","title":"Bad","category":"skills","version":"1","path":"../escape"}),
            ];
            p.index(index(entries));
            p
        }
        "missing-entries"|"null-entries"|"duplicate-header"|"unknown-header"|
        "bad-number"|"deep"|"invalid-json"|"invalid-utf8"|"bad-format"|"bad-category" => {
            let mut p=Plan::new(Expected::Fatal);
            let bytes=match scenario {
                "missing-entries"=>br#"{"format":1,"title":"Fixture","categories":[]}"#.to_vec(),
                "null-entries"=>br#"{"format":1,"title":"Fixture","categories":[],"entries":null}"#.to_vec(),
                "duplicate-header"=>br#"{"format":1,"format":1,"title":"Fixture","categories":[],"entries":[]}"#.to_vec(),
                "unknown-header"=>br#"{"format":1,"title":"Fixture","categories":[],"entries":[],"unknown":true}"#.to_vec(),
                "bad-number"=>br#"{"format":1,"title":"Fixture","categories":[],"entries":[{"unknown":1e999}]}"#.to_vec(),
                "deep"=>format!(r#"{{"format":1,"title":"Fixture","categories":[],"entries":[{{"unknown":{}0{}}}]}}"#,
                    "[".repeat(130),"]".repeat(130)).into_bytes(),
                "invalid-json"=>b"{bad".to_vec(),
                "invalid-utf8"=>vec![0xff,0x00],
                "bad-format"=>br#"{"format":2,"title":"Fixture","categories":[],"entries":[]}"#.to_vec(),
                "bad-category"=>br#"{"format":1,"title":"Fixture","categories":[{"id":"same","title":"a"},{"id":"same","title":"b"}],"entries":[]}"#.to_vec(),
                _=>unreachable!(),
            };
            p.index(bytes);
            p
        }
        "index-dir" => {
            let mut p=Plan::new(Expected::Fatal);
            p.dir(INDEX);
            p
        }
        "legacy-empty" => Plan::new(Expected::Fatal),
        "legacy-bad"|"legacy-valid" => {
            let valid=scenario=="legacy-valid";
            let mut p=Plan::new(Expected::Valid{entries:usize::from(valid),problems:usize::from(!valid)});
            p.trees.insert("example".into(),"fixture-tree".into());
            let bytes=if valid {
                b"---\nname: example\ndescription: Example skill\n---\n# Instructions\n".as_slice()
            } else { b"invalid frontmatter".as_slice() };
            p.file("example/SKILL.md",bytes);
            p
        }
        "legacy-limit" => {
            let mut p=Plan::new(Expected::Fatal);
            for i in 0..1001 {
                let id=format!("skill-{i:06}");
                p.file(format!("{id}/SKILL.md"),format!("---\nname: {id}\ndescription: Skill\n---\n# Instructions\n").into_bytes());
                p.trees.insert(id,format!("tree-{i}"));
            }
            p
        }
        _=>panic!("unknown scenario {scenario}"),
    }
}

fn error_chain<T>(r: anyhow::Result<T>) -> std::result::Result<T, String> {
    r.map_err(|error| format!("{error:#}"))
}
fn parity(p: &Plan, root: &Path, scenario: &str) {
    let staged=root.join("staging");
    let published=root.join("published");
    let a=error_chain(old::admission(&staged,&p.trees));
    let b=error_chain(new::admission(&staged,&p.trees));
    assert_eq!(a,b);
    // Final canonical read uses a distinct, identical synthetic published tree.
    let x=error_chain(old::snapshot(&published,&p.trees));
    let y=error_chain(new::snapshot(&published,&p.trees));
    assert_eq!(x,y);
    match p.expected {
        Expected::Fatal => { assert!(a.is_err()&&x.is_err()); }
        Expected::Valid{entries,problems} => {
            assert!(a.is_ok());
            let snapshot=x.unwrap();
            assert_eq!(snapshot.entries.len(),entries);
            assert_eq!(snapshot.entry_problems.len()+snapshot.duplicate_problems.len(),problems);
            assert_eq!(snapshot.root,published);
            if scenario=="legacy-bad" {assert!(snapshot.entry_problems[0].contains("Нет YAML frontmatter"));}
            if scenario=="legacy-valid" {assert_eq!(snapshot.entries[0].version,"fixture-tree");}
        }
    }
    println!("PARITY {scenario} {:?}",p.expected);
}

#[cfg(not(count_alloc))]
#[global_allocator]
static SYSTEM: std::alloc::System=std::alloc::System;

#[cfg(count_alloc)]
mod counter {
    use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicI64,AtomicU64,Ordering::Relaxed}};
    static LIVE:AtomicI64=AtomicI64::new(0);
    static PEAK:AtomicI64=AtomicI64::new(0);
    static CALLS:AtomicU64=AtomicU64::new(0);
    static REQUESTED:AtomicU64=AtomicU64::new(0);
    fn add(delta:i64, requested:usize) {
        let live=LIVE.fetch_add(delta,Relaxed)+delta;
        PEAK.fetch_max(live,Relaxed);
        CALLS.fetch_add(1,Relaxed);
        REQUESTED.fetch_add(requested as u64,Relaxed);
    }
    struct Counter;
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self,layout:Layout)->*mut u8 {
            let p=unsafe{System.alloc(layout)};
            if !p.is_null(){add(layout.size() as i64,layout.size());}p
        }
        unsafe fn alloc_zeroed(&self,layout:Layout)->*mut u8 {
            let p=unsafe{System.alloc_zeroed(layout)};
            if !p.is_null(){add(layout.size() as i64,layout.size());}p
        }
        unsafe fn dealloc(&self,p:*mut u8,layout:Layout) {
            LIVE.fetch_sub(layout.size() as i64,Relaxed);
            unsafe{System.dealloc(p,layout)}
        }
        unsafe fn realloc(&self,p:*mut u8,old:Layout,n:usize)->*mut u8 {
            let q=unsafe{System.realloc(p,old,n)};
            if !q.is_null(){add(n as i64-old.size() as i64,n);}q
        }
    }
    #[global_allocator]
    static COUNTER:Counter=Counter;
    pub fn begin()->(i64,u64,u64) {
        let baseline=LIVE.load(Relaxed);
        PEAK.store(baseline,Relaxed);
        (baseline,CALLS.load(Relaxed),REQUESTED.load(Relaxed))
    }
    pub fn finish(start:(i64,u64,u64))->(i64,i64,u64,u64) {
        (LIVE.load(Relaxed)-start.0,PEAK.load(Relaxed)-start.0,
            CALLS.load(Relaxed)-start.1,REQUESTED.load(Relaxed)-start.2)
    }
}
fn cpu_ns()->u64 {
    let now=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
    now.tv_sec as u64*1_000_000_000+now.tv_nsec as u64
}
#[inline(never)]
fn run(
    variant:&str, staged:&Path, published:&Path, trees:&BTreeMap<String,String>, both:bool,
)->bool {
    let result=match variant {
        "A"=>old::phase(staged,published,trees,both),
        "B"=>new::phase(staged,published,trees,both),
        _=>panic!("unknown variant"),
    };
    let ok=black_box(result.is_ok());
    drop(result);
    ok
}
fn main() {
    let args:Vec<String>=std::env::args().collect();
    assert!(args.len()>=4);
    let mode=args[1].as_str();let scenario=args[2].as_str();let root=Path::new(&args[3]);
    let p=plan(scenario);
    if mode=="prepare" {
        assert_eq!(args.len(),4);
        p.create(root);
        println!("PREPARED {scenario} {:?}",p.expected);
        return;
    }
    p.verify(root); // identical warm filesystem/source preflight, outside observed phase
    if mode=="parity" {
        assert_eq!(args.len(),4);
        parity(&p,root,scenario);
        return;
    }
    assert_eq!(args.len(),7);
    let variant=args[4].as_str();assert!(matches!(variant,"A"|"B"));
    let both=match args[5].as_str() {"admission"=>false,"both"=>true,_=>panic!("phase")};
    let repeats:usize=args[6].parse().unwrap();assert!(repeats>0);
    let staged=root.join("staging");let published=root.join("published");
    let expected=!matches!(p.expected,Expected::Fatal);
    if mode=="timing" {
        assert!(!cfg!(count_alloc));
        let start=Instant::now();let c=cpu_ns();
        let mut successes=0usize;
        for _ in 0..repeats {successes+=usize::from(run(black_box(variant),&staged,&published,&p.trees,both));}
        let cpu=cpu_ns()-c;let wall=start.elapsed().as_nanos();
        assert_eq!(successes,if expected{repeats}else{0});
        println!("TIME {scenario} {variant} {} {repeats} {successes} {cpu} {wall}",args[5]);
    } else {
        assert_eq!(mode,"memory");assert_eq!(repeats,1);
        #[cfg(count_alloc)] {
            let begin=counter::begin();
            let ok=run(variant,&staged,&published,&p.trees,both);
            let (kept,peak,calls,requested)=counter::finish(begin);
            assert_eq!(ok,expected);assert!(peak>=kept.max(0));
            println!("MEMORY {scenario} {variant} {} {} {kept} {peak} {calls} {requested}",args[5],usize::from(ok));
        }
        #[cfg(not(count_alloc))]
        panic!("Counting executable required");
    }
}
