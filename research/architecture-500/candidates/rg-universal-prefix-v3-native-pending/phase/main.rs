// CPU fixture: same-image, System allocator, no cfg(test) operation counters.
// Actual native rg/parsing parity is separately staged in regression tests.
mod query;
mod old;
mod new;

use query::SearchQuery;
use std::{hint::black_box, fs, path::PathBuf, time::{Instant, SystemTime, UNIX_EPOCH}};
struct FixtureDir(PathBuf);
impl Drop for FixtureDir {
    fn drop(&mut self) {
        // Only the uniquely-created fixture directory owned by this process.
        let _ = fs::remove_dir_all(&self.0);
    }
}
struct Scenario {
    name: String,
    query: SearchQuery,
    paths: Vec<String>,
    repeats: usize,
}
fn cpu_ns() -> u64 {
    fs::read_to_string("/proc/thread-self/schedstat").unwrap()
        .split_whitespace().next().unwrap().parse().unwrap()
}
fn sample(s: &Scenario, after: bool) -> (f64, f64) {
    // Query ownership is ready before timing in both arms; freeing consumed
    // arguments belongs to the selected processing path. This is not JSON
    // invocation, rg subprocess or complete tool latency.
    let queries: Vec<_> = (0..s.repeats).map(|_| s.query.clone()).collect();
    let cpu_start = cpu_ns();
    let wall_start = Instant::now();
    if after {
        for q in queries {
            black_box(new::run(black_box(q), black_box(&s.paths)));
        }
    } else {
        for q in queries {
            black_box(old::run(black_box(q), black_box(&s.paths)));
        }
    }
    let wall = wall_start.elapsed().as_nanos() as f64 / s.repeats as f64;
    let cpu = (cpu_ns() - cpu_start) as f64 / s.repeats as f64;
    (cpu, wall)
}
fn main() {
    let path = std::env::temp_dir().join(format!(
        "proteus-rg-universal-phase-{}-{}",
        std::process::id(), SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos()
    ));
    fs::create_dir(&path).unwrap();
    let dir = FixtureDir(path);
    fs::create_dir(dir.0.join("src")).unwrap();
    fs::create_dir(dir.0.join("docs")).unwrap();
    let wide: Vec<_> = (0..1000).map(|i| format!("src/indexed-{i:04}")).collect();
    let mut last = wide.clone();
    last.push("./".into());
    let mut first = vec!["./".to_owned()];
    first.extend(wide.clone());
    let mut seven = wide[..6].to_vec();
    seven.push("./".into());
    let mut eight = wide[..7].to_vec();
    eight.push("./".into());
    let docs: Vec<_> = (0..1000).map(|i| format!("docs/match-{i:04}.rs")).collect();
    let src: Vec<_> = (0..1000).map(|i| format!("src/indexed-{i:04}.rs")).collect();
    let mut dense_suffixes: Vec<_> = (0..32).map(|i| format!(".missing-{i}")).collect();
    dense_suffixes.push(".rs".into());
    let q = |starts: Vec<String>, ends: Vec<String>, max| {
        SearchQuery::new("needle", dir.0.clone(), max)
            .with_path_filters(starts, ends)
    };
    let rs = vec![".rs".to_owned()];
    let mut trials = vec![
        Scenario {name:"small-empty".into(),query:q(vec![],rs.clone(),20),paths:docs[..20].to_vec(),repeats:10000},
        Scenario {name:"small-one".into(),query:q(vec!["src/".into()],rs.clone(),20),paths:src[..20].to_vec(),repeats:4000},
        Scenario {name:"small-seven-broad".into(),query:q(seven,rs.clone(),20),paths:docs[..20].to_vec(),repeats:1000},
        Scenario {name:"eight-broad".into(),query:q(eight,rs.clone(),20),paths:docs[..20].to_vec(),repeats:1000},
        Scenario {name:"wide-no-broad".into(),query:q(wide,rs.clone(),1000),paths:src.clone(),repeats:32},
        Scenario {name:"wide-broad-first".into(),query:q(first,rs.clone(),1000),paths:docs.clone(),repeats:64},
        Scenario {name:"wide-broad-last".into(),query:q(last.clone(),rs,1000),paths:docs.clone(),repeats:32},
        Scenario {name:"wide-broad-last-dense-suffix".into(),query:q(last,dense_suffixes,1000),paths:docs,repeats:32},
    ];
    for broad in ["", "././"] {
        let mut prefixes = vec![broad.to_owned()];
        prefixes.extend((0..1000).map(|i| format!("src/indexed-{i:04}")));
        trials.push(Scenario {
            name: if broad.is_empty() { "wide-empty-first".into() } else { "wide-repeat-dot-first".into() },
            query: q(prefixes, vec![".rs".into()], 1000),
            paths: (0..1000).map(|i| format!("docs/match-{i:04}.rs")).collect(),
            repeats: 64,
        });
    }
    // A bare root-level prefix does not make the match predicate universal,
    // but old search_roots already returns "." on its first parent. This
    // wide no-witness/low-hit case isolates the extra lexical prescan.
    let mut bare_first = vec!["src".to_owned()];
    bare_first.extend((0..1000).map(|i| format!("src/indexed-{i:04}")));
    for hits in [0usize, 1, 20] {
        trials.push(Scenario {
            name: format!("wide-no-broad-bare-first-hits{hits}"),
            query: q(bare_first.clone(), vec![".rs".into()], 1000),
            paths: (0..hits).map(|i| format!("src/indexed-{i:04}.rs")).collect(),
            repeats: 256,
        });
    }
    // A real earlier workspace root must stop even if a later universal
    // would otherwise help matching. No second scan or predicate mutation.
    let mut hidden_broad = bare_first;
    hidden_broad.push("./".into());
    trials.push(Scenario {
        name: "wide-early-root-hidden-broad-hits20".into(),
        query: q(hidden_broad, vec![".rs".into()], 20),
        paths: (0..20).map(|i| format!("docs/match-{i:04}.rs")).collect(),
        repeats: 128,
    });
    // Repeated-hit ordinary controls: preserve the original cached verdict
    // even when zero or fewer than eight suffix filters remain after clearing
    // a universal start. Use 64 concrete prefixes to retain a real wide
    // query but keep the control matrix inexpensive.
    let concrete: Vec<_> = (0..64).map(|i| format!("src/repeated-{i}")).collect();
    for files in [1usize, 2] {
        let paths: Vec<_> = (0..files)
            .flat_map(|i| std::iter::repeat_n(format!("src/repeated-{i}.rs"), 512))
            .collect();
        for suffix_count in [0usize, 1, 7, 8] {
            let mut suffixes: Vec<_> = (0..suffix_count.saturating_sub(1))
                .map(|i| format!(".unused{i}")).collect();
            if suffix_count != 0 {
                suffixes.push(".rs".into());
            }
            for (position, label) in [(None, "none"), (Some(0), "first"), (Some(concrete.len()), "last")] {
                let mut prefixes = concrete.clone();
                if let Some(index) = position {
                    prefixes.insert(index, "./".into());
                }
                trials.push(Scenario {
                    name: format!("repeat-{files}-suffix{suffix_count}-{label}"),
                    query: q(prefixes, suffixes.clone(), paths.len()),
                    paths: paths.clone(),
                    repeats: if label == "first" { 128 } else { 32 },
                });
            }
        }
    }
    for s in trials {
        let (a, ac) = old::run(s.query.clone(), &s.paths);
        let (b, bc) = new::run(s.query.clone(), &s.paths);
        assert_eq!(a.get_program(), b.get_program(), "{}", s.name);
        assert_eq!(a.get_args().collect::<Vec<_>>(), b.get_args().collect::<Vec<_>>(), "{}", s.name);
        assert_eq!(a.get_current_dir(), b.get_current_dir(), "{}", s.name);
        assert_eq!(ac, bc, "{}", s.name);
        assert_eq!(ac, s.paths.len(), "{}", s.name);

        // Nine balanced interleaves, both old controls per bracket. No
        // warmup or counter data are mixed into the printed timed samples.
        let _ = sample(&s, false);
        let _ = sample(&s, true);
        for trial in 0..9 {
            let order = match trial % 3 {
                0 => [("A1",false),("B",true),("A2",false)],
                1 => [("B",true),("A1",false),("A2",false)],
                _ => [("A1",false),("A2",false),("B",true)],
            };
            for (label, after) in order {
                let (cpu,wall) = sample(&s, after);
                println!("{} {} {} repeats={} cpu_ns={cpu:.3} wall_ns={wall:.3}",
                         s.name, trial, label, s.repeats);
            }
        }
    }
}
