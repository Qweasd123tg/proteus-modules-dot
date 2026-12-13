// Test-only module, appended to a throwaway source tree, not the product patch.
#[cfg(test)]
mod arch55 {
    use super::*;
    use crate::{Files, Host};
    use proteus_extension::{ApiError, HttpPending, json};
    use std::sync::{Arc, Weak};
    const LIST: &str = "/workspace/list";
    const LEGACY: &str = "/sessions/current";
    fn setup() -> (Host, Files) {
        let mut host = Host::default();
        host.session = Some("/legacy-session".into());
        host.workspace = Some("/stale-hello".into());
        (host, Files::default())
    }

    fn ready(host: &Host, path: &str, expected: &[u8]) -> Weak<Value> {
        let mut snapshot = host.deferred_shared_api(LIST, &[("path", path)]).unwrap();
        assert_eq!(Arc::strong_count(&snapshot), 2);
        assert_eq!(Arc::weak_count(&snapshot), 0);
        assert!(Arc::get_mut(&mut snapshot).is_none());
        assert_eq!(serde_json::to_vec(&*snapshot).unwrap(), expected);
        Arc::downgrade(&snapshot)
    }

    fn panel(files: &mut Files, host: &Host) -> Value {
        let input = files.panel_inputs(host).unwrap();
        let body = Files::panel(&input);
        eprintln!("CASE {}", body);
        body
    }

    fn rows(view: &Value) -> &[Value] {
        view.list("children").last().unwrap().list("rows")
    }

    #[test]
    fn cached_current_and_retained_core_roots_entries_and_aliases() {
        for workspace in 0..5 {
            for cutoff in 0..3 {
                for body in 0..7 {
                    let mut raw = json!({});
                    match workspace {
                        0 => {}
                        1 => raw["workspace_path"] = Value::Null,
                        2 => raw["workspace_path"] = json!(""),
                        3 => raw["workspace_path"] = json!(5),
                        _ => raw["workspace_path"] = json!("/fixture/current"),
                    }
                    raw["truncated"] = match cutoff {
                        0 => json!(false),
                        1 => json!(true),
                        _ => json!("true"),
                    };
                    match body {
                        0 => {}
                        1 => raw["entries"] = Value::Null,
                        2 => raw["entries"] = json!(false),
                        3 => raw["entries"] = json!({}),
                        4 => raw["entries"] = json!([]),
                        5 => {
                            raw["entries"] =
                                json!([false,{},null,{"name":null,"path":4,"kind":"other"}])
                        }
                        _ => {
                            raw["entries"] = json!([
                                {"kind":"file","name":"é.rs","path":"././a/é.rs"},
                                {"kind":"other","name":"Ярлык","path":"a/other"},
                                {"kind":"symlink","name":"b","path":"win\\b"},
                                {"kind":"file","name":".git","path":"name-not-path"},
                                {"kind":"file","name":"visible","path":"./.git"},
                                {"kind":"file","name":"rs","path":"ars"}
                            ])
                        }
                    };
                    let (mut host, mut files) = setup();
                    let old = host.arch55_begin(LEGACY, None);
                    let listing = host.arch55_begin(LIST, Some(""));
                    assert!(files.panel_inputs(&host).err().unwrap().is::<HttpPending>());
                    assert!(host.arch55_unscoped_waiter(LIST));
                    assert!(!host.arch55_unscoped_waiter(LEGACY));
                    let encoded = serde_json::to_vec(&raw).unwrap();
                    host.arch55_finish(listing, Some(raw));
                    let weak = ready(&host, "", &encoded);
                    let first = panel(&mut files, &host);
                    assert_eq!(host.arch55_unscoped_waiter(LEGACY), workspace < 4);
                    assert_eq!(
                        rows(&first)[0]["label"],
                        if workspace < 4 {
                            "stale-hello"
                        } else {
                            "current"
                        }
                    );
                    let listed = files.project.cached("").unwrap();
                    assert_eq!(listed.truncated, cutoff == 1);
                    assert_eq!(
                        listed.entries.len(),
                        match body {
                            5 => 4,
                            6 => 5,
                            _ => 0,
                        }
                    );
                    if let Some(path) = listed.workspace_path.as_ref() {
                        assert_eq!(path.capacity(), path.len());
                    }
                    for entry in &listed.entries {
                        assert_eq!(entry.path.capacity(), entry.path.len());
                        if let EntryName::PathSuffix(start) = &entry.name {
                            assert_eq!(entry.name().as_ptr(), entry.path[*start..].as_ptr());
                        }
                    }
                    if body == 6 {
                        let v = &listed.entries;
                        assert_eq!(v[0].path, "a/é.rs");
                        assert!(matches!(&v[0].name, EntryName::PathSuffix(2)));
                        assert_eq!(v[1].name(), "Ярлык");
                        assert!(matches!(&v[1].name, EntryName::Override(_)));
                        assert!(matches!(&v[2].name, EntryName::PathSuffix(4)));
                        assert_eq!(v[2].kind, Kind::Symlink);
                        assert_eq!(v[3].path, ".git");
                        assert_eq!(v[3].name(), "visible");
                        assert!(matches!(&v[4].name, EntryName::Override(_)));
                    }
                    host.arch55_finish(
                        old,
                        Some(json!([
                            {"session_dir":"/x","workspace_path":"/wrong"},
                            {"session_dir":"/legacy-session","workspace_path":"/fixture/legacy"}
                        ])),
                    );
                    let final_panel = panel(&mut files, &host);
                    let root = &rows(&final_panel)[0];
                    let (label, cwd) = if workspace < 4 {
                        ("legacy", "/fixture/legacy")
                    } else {
                        ("current", "/fixture/current")
                    };
                    assert_eq!(root["label"], label);
                    assert_eq!(root["hint"], cwd);
                    assert_eq!(root["menu"][2]["action"], "copy");
                    assert_eq!(root["menu"][2]["value"], cwd);
                    let untouched = weak.upgrade().unwrap();
                    assert_eq!(Arc::strong_count(&untouched), 2);
                    assert_eq!(serde_json::to_vec(&*untouched).unwrap(), encoded);
                    drop(untouched);
                    host.invalidate_http_reads();
                    assert!(weak.upgrade().is_none());
                    assert_eq!(panel(&mut files, &host), final_panel);
                }
            }
        }
    }

    #[test]
    fn stale_pending_truncated_pruned_error_and_retry() {
        let (mut host, mut files) = setup();
        let tx = host.arch55_begin(LIST, Some(""));
        host.arch55_finish(tx,Some(json!({"workspace_path":"/fixture/current","entries":[{"kind":"file","name":"selected.txt","path":"selected.txt"}]})));
        files.selected = Some("selected.txt".into());
        let first = panel(&mut files, &host);
        assert_eq!(rows(&first)[1]["selected"], true);
        for truncated in [true, false] {
            host.invalidate_http_reads();
            files.project.invalidate(false);
            let tx = host.arch55_begin(LIST, Some(""));
            if truncated {
                assert_eq!(panel(&mut files, &host), first);
            }
            host.arch55_finish(tx, Some(json!({"entries":[],"truncated":truncated})));
            assert_eq!(rows(&panel(&mut files, &host)).len(), 1);
            assert_eq!(files.selected.is_some(), truncated);
        }
        host.invalidate_http_reads();
        files.project.invalidate(true);
        let tx = host.arch55_begin(LIST, Some(""));
        host.arch55_finish(tx, None);
        let error = files.panel_inputs(&host).err().unwrap();
        assert_eq!(error.downcast_ref::<ApiError>().unwrap().status, 503);
        assert!(files.project.cached("").is_none());
        host.invalidate_http_reads();
        files.project.invalidate(false);
        let tx = host.arch55_begin(LIST, Some(""));
        host.arch55_finish(tx, Some(json!({"entries":[]})));
        assert_eq!(rows(&panel(&mut files, &host)).len(), 1);
    }

    #[test]
    fn fold_and_expand_via_live_panel_routes() {
        let (mut host, mut files) = setup();
        for (path, raw) in [
            (
                "",
                json!({"workspace_path":"/fixture/current","entries":[{"name":"src","path":"src","kind":"directory"},{"name":"sample.py","path":"sample.py","kind":"file"}]}),
            ),
            (
                "src",
                json!({"entries":[{"name":"lib","path":"src/lib","kind":"directory"}]}),
            ),
            (
                "src/lib",
                json!({"entries":[{"name":"mod.rs","path":"src/lib/mod.rs","kind":"file"}]}),
            ),
        ] {
            let tx = host.arch55_begin(LIST, Some(path));
            let encoded = serde_json::to_vec(&raw).unwrap();
            host.arch55_finish(tx, Some(raw));
            let _ = ready(&host, path, &encoded);
        }
        let closed = panel(&mut files, &host);
        assert_eq!(rows(&closed)[1]["label"], "src/lib");
        assert_eq!(rows(&closed)[1]["id"], "src");
        files.file(&host, "src", "select");
        let opened = panel(&mut files, &host);
        assert_eq!(rows(&opened)[2]["label"], "mod.rs");
        assert_eq!(rows(&opened)[3]["label"], "sample.py");
        files.file(&host, "src", "collapse");
        files.operation(&mut host, "x", "expand-all", &json!("src/lib"));
        let reopened = panel(&mut files, &host);
        assert_eq!(rows(&reopened)[2]["label"], "mod.rs");
    }
}
