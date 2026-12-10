#![cfg(test)]
#![allow(dead_code)]

#[path = "old_recent.rs"]
mod old_recent;
#[path = "new_recent.rs"]
mod new_recent;

use std::path::Path;

fn compare(paths: &[&str], candidate: &str) -> bool {
    let path = Path::new(candidate);
    let input = serde_json::to_value(paths).unwrap();
    let old: old_recent::RecentWorkspaces = serde_json::from_value(input.clone()).unwrap();
    let mut new: new_recent::RecentWorkspaces = serde_json::from_value(input).unwrap();
    let mut touched = old.clone();
    touched.touch(path);
    let before_submits = old != touched;
    let after_submits = new.touch_changes(path);
    assert_eq!(before_submits, after_submits, "{paths:?} + {candidate:?}");
    if after_submits {
        new.touch(path);
    }
    let expected = if before_submits { touched } else { old };
    assert_eq!(
        serde_json::to_vec(&expected).unwrap(),
        serde_json::to_vec(&new).unwrap(),
        "{paths:?} + {candidate:?}",
    );
    !after_submits
}

#[test]
fn launcher_guard_keeps_exact_persisting_decisions_and_serialized_bytes() {
    let mut comparisons = 0;
    let mut noops = 0;
    for len in 0..=14 {
        for mask in 0..1usize << len {
            let paths: Vec<_> = (0..len)
                .map(|index| if mask & (1 << index) == 0 { "/ws/a" } else { "/ws/b" })
                .collect();
            for candidate in ["/ws/a", "/ws/b", "/ws/c"] {
                noops += usize::from(compare(&paths, candidate));
                comparisons += 1;
            }
        }
    }
    for paths in [
        vec!["/ws/a/.", "/ws/b"],
        vec!["/ws//a", "/ws/a/."],
        vec!["/ws/b", "/ws/a"],
        vec!["./relative", "relative", "elsewhere"],
        vec!["./relative", "/ws/a"],
        vec!["/ws/b/", "/ws/a", "/ws/b//"],
    ] {
        for candidate in ["/ws/a", "/ws/a/.", "/ws/b/", "relative"] {
            noops += usize::from(compare(&paths, candidate));
            comparisons += 1;
        }
    }
    println!("decisions_and_exact_json={comparisons} no_op_guards={noops}");
}
