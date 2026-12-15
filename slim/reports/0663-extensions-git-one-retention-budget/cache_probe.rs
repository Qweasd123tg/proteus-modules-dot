// Append to a disposable copy of packages/git/src/cache.rs; see README.
use serde_json::json;
use std::hint::black_box;
use std::time::Instant;

fn price(raw: &Value) -> usize {
    serde_json::to_vec(raw).unwrap().len()
}

#[derive(Debug, PartialEq)]
struct Row {
    num: usize,
    bytes: usize,
    sequence: u64,
}

// No running total, no VecDeque. Truncate the oldest prefix until both bounds hold.
fn add(rows: &mut Vec<Row>, row: Row, n: usize, cap: usize, mutable: bool) {
    if mutable || row.bytes <= cap {
        rows.retain(|old| old.num != row.num);
    }
    if row.bytes <= cap {
        rows.push(row);
        while rows.len() > n || rows.iter().map(|it| it.bytes as u128).sum::<u128>() > cap as u128 {
            rows.remove(0);
        }
    }
}

fn touch(rows: &mut Vec<Row>, wanted: usize) -> Option<u64> {
    let i = rows.iter().position(|r| r.num == wanted)?;
    let row = rows.remove(i);
    let value = row.sequence;
    rows.push(row);
    Some(value)
}

fn verify() {
    let mut nsteps = 0;
    for n in [0, 1, 2, 3, 8, 16] {
        for cap in [0, 1, 39, 64, 95, 128, 255, 400, 1024, BYTES, usize::MAX] {
            let mut work = WorkingCache {
                retention: Retention::with_limits(n, cap),
                ..Default::default()
            };
            let mut history = HistoryCache {
                retention: Retention::with_limits(n, cap),
            };
            let (mut w, mut h) = (Vec::new(), Vec::new());
            let mut rng = 31_u64;
            for step in 0_u64..1024 {
                rng = rng
                    .wrapping_mul(6364136223846793005)
                    .wrapping_add(1442695040888963407);
                let num = (rng >> 32) as usize % 28;
                let path = format!("файл-{num}");
                let short = format!("s{num}");
                let full = format!("full-{num}");
                let patch = ["small", "ёж\n\u{0}☕\\\"", "", "🧩"][rng as usize % 4]
                    .repeat((rng >> 42) as usize % 24 + 1);
                let op = rng >> 60;
                match op {
                    0..=8 => {
                        let raw = json!({"patch":patch, "revision":short, "sequence": step});
                        add(
                            &mut w,
                            Row {
                                num,
                                bytes: path.len() + price(&raw),
                                sequence: step,
                            },
                            n,
                            cap,
                            true,
                        );
                        work.insert(path, WorkingDiff::shared(raw));
                        let raw = json!({"hash":full,"short":short,"patch":patch, "sequence":step});
                        add(
                            &mut h,
                            Row {
                                num,
                                bytes: short.len() + full.len() + price(&raw),
                                sequence: step,
                            },
                            n,
                            cap,
                            false,
                        );
                        let mode = if step % 2 == 0 {
                            CommitView::Inspector
                        } else {
                            CommitView::Full
                        };
                        history.insert_projected(&short, raw, mode);
                    }
                    9..=12 => {
                        let seen = work
                            .get(&path)
                            .map(|d| d.data()["sequence"].as_u64().unwrap());
                        assert_eq!(seen, touch(&mut w, num));
                        let by = if step % 2 == 0 { &short } else { &full };
                        let seen = history
                            .projected_commit(by)
                            .map(|(_, e)| e.fields["sequence"].as_u64().unwrap());
                        assert_eq!(seen, touch(&mut h, num));
                    }
                    13 => {
                        work.remove(&path);
                        w.retain(|r| r.num != num);
                    }
                    14 => {
                        let mut rows = vec![json!({"path":path,"revision":"mismatch"})];
                        rows.extend((0..28).filter(|key|(key+num)%3!=0)
                            .map(|key| json!({"path":format!("файл-{key}"), "revision":format!("s{key}")})));
                        work.retain_revisions(&rows);
                        w.retain(|r| (r.num + num) % 3 != 0);
                    }
                    _ => {
                        work.read_from("left");
                        work.read_from("right");
                        work.release_reader("left");
                        assert_eq!(work.retention.entries.len(), w.len());
                        work.release_reader("other");
                        work.release_reader("right");
                        w.clear();
                    }
                }
                let actual_w: Vec<_> = work
                    .retention
                    .entries
                    .iter()
                    .map(|row| Row {
                        num: row
                            .entry
                            .path
                            .strip_prefix("файл-")
                            .unwrap()
                            .parse()
                            .unwrap(),
                        bytes: row.bytes,
                        sequence: row.entry.diff.data()["sequence"].as_u64().unwrap(),
                    })
                    .collect();
                let actual_h: Vec<_> = history
                    .retention
                    .entries
                    .iter()
                    .map(|row| Row {
                        num: row.entry.aliases[0]
                            .strip_prefix("full-")
                            .unwrap()
                            .parse()
                            .unwrap(),
                        bytes: row.bytes,
                        sequence: row.entry.value.fields["sequence"].as_u64().unwrap(),
                    })
                    .collect();
                assert_eq!(actual_w, w, "work {n}/{cap} step {step}");
                assert_eq!(actual_h, h, "history {n}/{cap} step {step}");
                let identity = |rows: &[Row]| {
                    rows.iter().fold(0_u64, |a, r| {
                        a.wrapping_mul(65537)
                            ^ r.sequence
                            ^ ((r.bytes as u64) << 17)
                            ^ ((r.num as u64) << 48)
                    })
                };
                println!("{:016x} {:016x}", identity(&actual_w), identity(&actual_h));
                nsteps += 1;
            }
        }
    }
    assert_eq!(nsteps, 67584);
    // Sweep both sides of exact-fit and ensure invalid work does not evict a sibling.
    for delta in [-1_isize, 0, 1] {
        let a = json!({"patch":"é\t"});
        let b = json!({"patch":"🧩\n"});
        let cost = price(&a) + price(&b) + 2;
        let mut work = WorkingCache {
            retention: Retention::with_limits(3, cost.checked_add_signed(delta).unwrap()),
            ..Default::default()
        };
        work.insert("a".into(), WorkingDiff::shared(a));
        work.insert("b".into(), WorkingDiff::shared(b));
        assert_eq!(work.get("a").is_some(), delta >= 0);
        assert!(work.get("b").is_some());
        let commit = json!({"hash":"full","short":"s","patch":"same"});
        let diff = json!({"patch":"same"});
        let cap = price(&commit) + price(&diff) + 2 * "fulls".len() + "p".len();
        let mut history = HistoryCache {
            retention: Retention::with_limits(3, cap.checked_add_signed(delta).unwrap()),
        };
        let m = history.insert_commit("s", commit);
        let d = history.insert_diff("full", "p", diff);
        assert!(Arc::ptr_eq(
            m.text.as_ref().unwrap(),
            d.text.as_ref().unwrap()
        ));
        assert_eq!(history.projected_commit("s").is_some(), delta >= 0);
        assert!(Arc::ptr_eq(&history.diff("s", "p").unwrap(), &d));
    }
}

// Time actual admissions and newest-entry hits. Payloads and lookup keys are
// made once; owned clones, JSON accounting, alias work and evictions stay timed.
fn costs(count: usize) {
    let filter = std::env::args().nth(2);
    let size = std::env::args().nth(3).map(|n| n.parse::<usize>().unwrap());
    for n in [1, 8, 16] {
        if size.is_some_and(|size| n != size) {
            continue;
        }

        let mut w = WorkingCache::default();
        let mut h = HistoryCache::default();
        let paths: Vec<_> = (0..n).map(|i| format!("src/mod-{i:02}.rs")).collect();
        let values: Vec<_> = paths
            .iter()
            .map(|p| json!({"hash":format!("full-{p}"),"short":p,"patch":"+stand-in\n"}))
            .collect();
        let diffs: Vec<_> = values
            .iter()
            .map(|v| WorkingDiff::shared(v.clone()))
            .collect();
        for (i, path) in paths.iter().enumerate() {
            w.insert(path.clone(), Rc::clone(&diffs[i]));
            h.insert_commit(path, values[i].clone());
        }
        let timed = |label: &str, step: &mut dyn FnMut(usize)| {
            if filter.as_deref().is_some_and(|wanted| wanted != label) {
                return;
            }
            let start = Instant::now();
            for i in 0..count {
                step(black_box(i % n));
            }
            println!(
                "{label} {n} {:.4}",
                start.elapsed().as_nanos() as f64 / count as f64
            );
        };
        timed("work", &mut |i| {
            w.insert(paths[i].clone(), Rc::clone(&diffs[i]))
        });
        timed("history", &mut |i| {
            black_box(h.insert_commit(&paths[i], values[i].clone()));
        });
        timed("work_hit", &mut |_| {
            black_box(w.get(black_box(paths.last().unwrap())).unwrap());
        });
        timed("history_hit", &mut |_| {
            black_box(
                h.projected_commit(black_box(paths.last().unwrap()))
                    .unwrap(),
            );
        });
        assert_eq!(w.retention.entries.len(), n);
        assert_eq!(h.retention.entries.len(), n);
    }
}

pub(super) fn run_probe() {
    if let Some(n) = std::env::args().nth(1) {
        costs(n.parse().unwrap());
    } else {
        verify();
    }
}
