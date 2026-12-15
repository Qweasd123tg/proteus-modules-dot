use std::collections::{BTreeMap, BTreeSet};
use std::cell::RefCell;

use proteus_extension::{json, Value, Result, HttpPending};

mod paths;
mod tree;
use tree::{Project, Listing, Line};

type Files = BTreeMap<String, Value>;

#[derive(Clone, Copy, Debug)]
enum Action {
    Paint, Open, Close, Reveal, Clear, Move, OpenAll, Resume, NearbyRefresh, FullRefresh,
    Park, ClearCache,
}

fn tree(entries: &[String], truncated: bool) -> Files {
    let mut dirs: BTreeMap<String, Vec<Value>> = std::iter::once((String::new(), Vec::new())).collect();
    for path in entries {
        let root = paths::parent(path);
        dirs.entry(root.to_owned()).or_default().push(json!({
            "name": paths::name(path), "path": path, "kind": "directory"
        }));
        dirs.entry(path.clone()).or_insert_with(|| vec![json!({
           "name":"readme.md", "path": format!("{path}/readme.md"), "kind":"file"
        })]);
    }
    dirs.into_iter().map(|(path, children)| {
        let partial = truncated && path.ends_with("β");
        (path, json!({"entries":children,"workspace_path":"fixture","truncated":partial}))
    }).collect()
}

fn branch(prefix: &str, depth: usize) -> Vec<String> {
    (0..depth).map(|i| {
        std::iter::once(prefix)
            .chain(std::iter::repeat_n("β", i))
            .collect::<Vec<_>>()
            .join("/")
    }).collect()
}

fn cold_chain() -> Files {
    let entries = branch("late", 39);
    let mut dirs = Files::new();
    for (index, path) in std::iter::once(&String::new()).chain(entries.iter()).enumerate() {
        let children = entries.get(index).map(|child| json!([{
             "name": paths::name(child), "path": child,"kind":"directory"
        }])).unwrap_or_else(|| json!([{"name":"leaf","path":format!("{path}/leaf"),"kind":"file"}]));
        dirs.insert(path.clone(), json!({"entries":children, "workspace_path":"fixture"}));
    }
    dirs
}

fn frame(project: &mut Project, loader: &mut impl FnMut(&str) -> Result<Listing>) -> Vec<Line> {
    let mut rows = Vec::new();
    let result = project.visit_lines(|label| label.unwrap_or("fixture").into(), loader, |line| rows.push(line));
    match result {
        Ok(truncated) => print!("frame complete={} ", !truncated),
        Err(error) => print!("frame error={error} "),
    };
    for row in &rows {
        print!("{:?}:{:?}:{:?}:{}:{:?};", row.path(), row.id(), row.label(), row.depth, row.kind);
    }
    println!();
    rows
}

fn chain_paths() {
    let fixture = cold_chain();
    let chain = branch("late", 39);
    for mode in 0..9 {
        let mut p = Project::default();
        let frontier = std::cell::Cell::new(0usize);
        let mut load = |path: &str| -> Result<Listing> {
            let depth = if path.is_empty() {0} else {1 + path.matches('/').count()};
            print!("read({depth}) ");
            if depth > frontier.get() {
                return Err(HttpPending.into());
            }
            Ok(Listing::parse(&fixture[path]))
        };
        frame(&mut p, &mut load);
        p.expand("late", &mut load);
        for depth in 1usize..=40 {
            println!("cold phase {mode} {depth}");
            frontier.set(depth);
            let path = chain.get(depth.saturating_sub(1)).map(String::as_str).unwrap_or("late");
            if matches!(depth, 2 | 30 | 33) {
                match mode {
                    1 => p.collapse(path),
                    2 => { p.clear_expanded_subtree(path); p.reveal(&format!("{path}/file")); },
                    3 => { p.moved(path, "destination"); p.reveal(&format!("{path}/file")); },
                    4 => p.reveal(&format!("{path}/file")),
                    5 => { p.expand_all(path, &mut load); p.continue_expansion(&mut load); },
                    6 => p.invalidate(true),
                    7 => p.release_idle_listings(None),
                    8 => p.clear_listings(),
                    _ => {}
                }
            }
            let row = frame(&mut p, &mut load);
            let open = chain.iter().filter(|dir| p.is_expanded(dir)).collect::<Vec<_>>();
            println!("open {open:?} owners={:?}", tree::open_state(&p));
            if mode == 0 {
                assert_eq!(open.len(), (depth + 1).min(33));
                assert_eq!(row[1].id(), "late");
                assert_eq!(row[1].kind.expanded(), Some(true));
            }
        }
    }
}

fn random_sequences() {
    let roots = ["src", "src-other", "папка", "second", "empty", "bin", "other"];
    let mut entries = roots.into_iter().flat_map(|root| branch(root, 5)).collect::<Vec<_>>();
    entries.extend((0..35).map(|index| format!("src/d{index:02}")));
    let reduced = entries.iter().filter(|p| !paths::within(p, "second") && !p.ends_with("/β/β/β/β")).cloned().collect::<Vec<_>>();
    let full = tree(&entries, false);
    let partial = tree(&entries, true);
    let smaller = tree(&reduced, false);
    let universe = entries.iter().cloned().chain(["".into(), "missing".into(), "missing/child".into(), "src-other/β/β/".into(), "src-other//β".into()]).collect::<BTreeSet<_>>().into_iter().collect::<Vec<_>>();

    for seed in 1u64..=36 {
        let mut p = Project::default();
        let mut n = seed;
        let mut next = || {
            n ^= n << 13;
            n ^= n >> 7;
            n ^= n << 17;
            n as usize
        };
        let mut rows = Vec::<Line>::new();
        for step in 0..128 {
            let how = next();
            let first = next();
            let second = next();
            let intended = if rows.len() > 1 && how & 1 == 0 {
                rows[first % rows.len()].path()
            } else { &universe[first % universe.len()] };
            let dest = &universe[second % universe.len()];
            let variant = (how >> 12) % 3;
            let mode = (how >> 9) % 7;
            let source = [&full, &partial, &smaller][variant];
            let reads = RefCell::new(Vec::new());
            let mut load = |path: &str| {
                reads.borrow_mut().push(path.to_owned());
                let length = path.bytes().fold(0u32, |a,b| a.wrapping_mul(19).wrapping_add(b.into()));
                if !path.is_empty() && (length % 3 == 0 || path.starts_with("bin")) {
                    if mode == 0 { return Err(proteus_extension::anyhow!("fixture error")); }
                    if mode == 1 || mode == 2 { return Err(HttpPending.into()); }
                }
                source.get(path).map(Listing::parse)
                    .ok_or_else(|| proteus_extension::anyhow!("no listing"))
            };
            use Action::*;
            let action = [Paint, Open, Open, Close, Reveal, Clear, Move, OpenAll, Resume,
                NearbyRefresh, FullRefresh, Park, ClearCache][(how >> 2) % 13];
            print!("{seed} {step} {action:?} {intended:?} {dest:?} {variant} {mode}: ");
            match action {
                Paint => (),
                Open => p.expand(intended, &mut load),
                Close => p.collapse(intended),
                Reveal => p.reveal(intended),
                Clear => p.clear_expanded_subtree(intended),
                Move => p.moved(intended, dest),
                OpenAll => p.expand_all(intended, &mut load),
                Resume => p.continue_expansion(&mut load),
                NearbyRefresh => p.invalidate(false),
                FullRefresh => p.invalidate(true),
                Park => p.release_idle_listings(Some(intended)),
                ClearCache => p.clear_listings(),
            }
            rows = frame(&mut p, &mut load);
            let flags = universe.iter().map(|path| (p.is_expanded(path), p.exists(path), p.kind(path))).collect::<Vec<_>>();
            println!("reads={:?} flags={flags:?} owners={:?}", reads.into_inner(), tree::open_state(&p));
        }
    }
}


// A move can collide with a folder already awaiting an independent read.
fn rename_collision() {
    for clear in [false, true] {
        let mut p = Project::default();
        let root = json!({"entries":[
            {"name":"old","path":"old","kind":"directory"},
            {"name":"later","path":"later","kind":"directory"}
        ]});
        let mut cold = |path: &str| {
            if path.is_empty() { return Ok(Listing::parse(&root)); }
            Err(HttpPending.into())
        };
        frame(&mut p, &mut cold);
        p.expand("old", &mut cold);
        p.expand("later", &mut cold);
        p.moved("old", "later");
        if clear {
            p.moved("", "ignored");
        }
        println!("rename states {:?}", tree::open_state(&p));
        let mut warm = |path: &str| match path {
            "" => Ok(Listing::parse(&root)),
            "later" => Ok(Listing::parse(&json!({"entries":[
                {"name":"hidden","path":"later/hidden","kind":"directory"}
            ]}))),
            "later/hidden" => Ok(Listing::parse(&json!({"entries":[
                {"name":"leaf","path":"later/hidden/leaf","kind":"file"}
            ]}))),
            _ => Err(HttpPending.into()),
        };
        let rows = frame(&mut p, &mut warm);
        assert!(!p.is_expanded("old"));
        assert_eq!(p.is_expanded("later/hidden"), !clear);
        assert_eq!(rows.iter().any(|row| row.path() == "later/hidden/leaf"), !clear);
    }
}

fn main() {
    rename_collision();
    chain_paths();
    random_sequences();
}
