#[cfg(test)]
mod arch65 {
    use super::*;
    const FILE: &str = "src/🎈.rs";
    const DIFF: &str = "src/🎈.rs · diff";
    const ALL: &str = "Все изменения";
    const GRAPH: &str = "Граф коммитов";
    const COMMIT: &str = "Коммит abc1234";
    const OLD: &str = "unknown app-server HTTP endpoint";

    fn fixture(target: &str, status: u16, bad: bool) -> (Git, Host) {
        let (mut g, mut h) = (Git::default(), Host::default());
        h.arch65_message(
            &mut g,
            json!({"type":"context","context":"c","session_dir":"/synthetic","workspace":"/w"}),
        );
        let mut seed = |path: &str, q: &[(&str, &str)], rev: Option<&str>, value: Value| {
            let status = if path == target { status } else { 200 };
            let answer = if status == 200 {
                value
            } else {
                Value::from(if bad { "other" } else { OLD })
            };
            h.arch65_seed(path, q, rev, status, answer);
        };
        let changes = json!({"repository":true,"refs_revision":"r1","branch":"main","entries":[{"path":FILE,"revision":"v","status":"modified","unstaged":"modified","added":1}]});
        seed("/workspace/changes", &[], None, changes);
        seed(
            "/workspace/changes",
            &[("view", "summary")],
            None,
            json!({"repository":true,"count":1}),
        );
        seed(
            "/workspace/changes/refs",
            &[],
            None,
            if bad {
                json!({})
            } else {
                json!({"refs_revision":"r1"})
            },
        );
        seed(
            "/workspace/commit",
            &[("hash", "abc1234")],
            None,
            json!({"hash":"abc1234000000000000000000000000000000000","short":"abc1234","summary":"Title","patch":"+abc"}),
        );
        seed(
            "/workspace/log",
            &[("limit", "100"), ("skip", "0"), ("all", "true")],
            None,
            json!({"entries":[]}),
        );
        seed(
            "/workspace/branches",
            &[],
            None,
            json!({"current":"main","branches":[{"name":"main"}]}),
        );
        for p in [FILE, "", "Коммит xyz", ALL, GRAPH, "Коммит abc1234", "ещё"] {
            let rev = if p == FILE { Some("v") } else { None };
            seed(
                "/workspace/diff",
                &[("path", p)],
                rev,
                json!({"path":p,"revision":"v","patch":"+abc"}),
            );
        }
        (g, h)
    }
    fn show(g: &mut Git, h: &mut Host, view: &str, surface: &str, arg: Option<&str>, hidden: bool) {
        let m = json!({"type":"render","view":view,"surface":surface,"context":"c","session_dir":"/synthetic","argument":arg,"hidden":hidden});
        eprintln!("RENDER {}", m);
        h.arch65_message(g, m);
        let state = json!([
            g.diffs.arch65_status(view),
            g.change_pages.contains_key(view),
            g.has_detailed_snapshot,
            g.legacy_graph_poll,
            g.graph_revision,
            g.graph.is_some(),
            g.deadline.is_some(),
            g.graph_deadline.is_some(),
            g.badge_summary.is_some(),
            h.is_shown(view)
        ]);
        eprintln!("STATE {}", state);
    }
    fn doc(g: &mut Git, h: &mut Host, arg: &str) {
        show(g, h, "v", "document", Some(arg), false);
    }
    #[test]
    fn routing() {
        println!("\nBEGIN65");
        let args = [
            DIFF,
            ALL,
            GRAPH,
            COMMIT,
            FILE,
            "Коммит xyz",
            "Все изменения · diff",
            "Граф коммитов · diff",
            "Коммит abc1234 · diff",
            "",
            "ещё",
        ];
        for route in args {
            for (failure, status, bad) in [
                ("", 200, false),
                ("/workspace/changes", 503, false),
                ("/workspace/changes", 0, false),
                ("/workspace/changes/refs", 404, false),
                ("/workspace/changes/refs", 404, true),
                ("/workspace/changes/refs", 200, true),
                ("/workspace/changes/refs", 0, false),
                ("/workspace/diff", 503, false),
                ("/workspace/diff", 0, false),
                ("/workspace/commit", 503, false),
                ("/workspace/commit", 0, false),
                ("/workspace/log", 0, false),
                ("/workspace/log", 503, false),
            ] {
                let (mut g, mut h) = fixture(failure, status, bad);
                eprintln!("CASE {}", json!(["isolated", route, failure, status, bad]));
                doc(&mut g, &mut h, route);
                let work = !matches!(route, GRAPH | COMMIT);
                assert_eq!(g.diffs.arch65_status("v").0, work);
                assert_eq!(
                    g.legacy_graph_poll,
                    route == GRAPH && failure == "/workspace/changes/refs" && status == 404 && !bad
                );
                if !work && route != GRAPH {
                    assert!(g.deadline.is_none())
                }
                if failure.is_empty() {
                    assert!(h.is_shown("v"));
                }
                if work && failure == "/workspace/changes" {
                    assert!(g.deadline.is_none());
                }
                if route == GRAPH && failure.is_empty() {
                    assert!(g.graph.is_some() && g.deadline.is_none());
                }
                if route == DIFF && failure.is_empty() {
                    assert_eq!(g.diffs.arch65_status("v").2, 1);
                }
                if route == ALL && failure.is_empty() {
                    assert!(g.change_pages.contains_key("v"));
                }
            }
        }
        for first in args {
            for second in args {
                let (mut g, mut h) = fixture("", 200, false);
                eprintln!("CASE {}", json!(["rebind", first, second]));
                doc(&mut g, &mut h, first);
                doc(&mut g, &mut h, second);
                let work = !matches!(second, GRAPH | COMMIT);
                assert_eq!(g.diffs.arch65_status("v").0, work);
                assert_eq!(g.change_pages.contains_key("v"), second == ALL);
                if !work {
                    assert_eq!(g.diffs.arch65_status("v").2, 0);
                }
            }
        }
        for (surface, arg, hidden) in [
            ("panel", None, true),
            ("panel", None, false),
            ("badge", Some(ALL), false),
            ("popup", None, false),
            ("page", Some(DIFF), false),
            ("preview", None, false),
            ("document", Some(DIFF), false),
            ("document", Some(COMMIT), false),
            ("document", Some(ALL), false),
            ("document", None, false),
        ] {
            let (mut g, mut h) = fixture("", 200, false);
            eprintln!("CASE {}", json!(["multi", surface, arg, hidden]));
            show(&mut g, &mut h, "other", surface, arg, hidden);
            g.graph_deadline = None;
            g.deadline = None;
            doc(&mut g, &mut h, GRAPH);
            let full =
                !hidden && (surface == "panel" || surface == "document" && arg != Some(COMMIT));
            assert_eq!(g.deadline.is_some(), full);
            doc(&mut g, &mut h, ALL);
            show(&mut g, &mut h, "v", surface, arg, false);
            assert_eq!(
                g.diffs.arch65_status("v").0,
                surface == "document" && arg != Some(COMMIT)
            );
            assert_eq!(
                g.change_pages.contains_key("v"),
                surface == "document" && arg == Some(ALL)
            );
            for view in ["v", "other"] {
                h.arch65_message(&mut g, json!({"type":"close","view":view}));
            }
            assert_eq!(g.diffs.arch65_status("v"), (false, 0, 0, 0));
            assert!(g.change_pages.is_empty());
        }
        println!("\nEND65");
    }
}
