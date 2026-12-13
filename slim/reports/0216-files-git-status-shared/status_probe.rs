// One local test appended to the throwaway Files git.rs. No real repository.
#[cfg(test)]
mod arch57 {
    use super::*;
    use crate::{Files, Line, LineKind};
    use proteus_extension::json;
    use std::sync::Arc;
    const CURRENT: &str = "/workspace/changes/paths";
    const LEGACY: &str = "/workspace/changes";
    const ABSENT: &str = "unknown app-server HTTP endpoint";
    const FILE: &str = "src/файл.rs";
    fn fixture() -> (Host, Files) {
        let mut host = Host::default();
        host.session = Some("/fixture".into());
        host.workspace = Some("/project".into());
        (host, Files::default())
    }

    #[test]
    fn status_refresh_keeps_only_the_exact_fallback_and_projects_shared_results() {
        for err in [
            (404, "session not found"),
            (404, "unknown app-server HTTP endpoint "),
            (400, ABSENT),
            (500, ABSENT),
            (503, "retry later"),
        ] {
            let (mut host, mut files) = fixture();
            let tx = host.arch57_begin(CURRENT);
            let _old = host.arch57_begin(LEGACY);
            files.refresh(&host);
            assert!(files.git_pending && host.arch57_waiter(CURRENT));
            host.arch57_finish(tx, Err(err));
            let failure = Git::poll(&host, &mut files.legacy_git_status)
                .err()
                .unwrap();
            let problem = failure.downcast_ref::<ApiError>().unwrap();
            assert_eq!((problem.status, problem.message.as_str()), err);
            files.refresh(&host);
            assert!(!files.git_pending && !files.legacy_git_status && !host.arch57_waiter(LEGACY));
        }
        for (raw, expected) in [
            ("added", Some(Status::Added)),
            ("untracked", Some(Status::Added)),
            ("modified", Some(Status::Modified)),
            ("renamed", Some(Status::Modified)),
            ("deleted", Some(Status::Deleted)),
            ("conflict", Some(Status::Conflict)),
            ("unknown", None),
            ("", None),
            ("$bool", None),
            ("$nil", None),
            ("$missing", None),
        ] {
            for repository in [true, false] {
                let mut prior = None;
                for legacy in [false, true] {
                    let (mut host, mut files) = fixture();
                    let cur = host.arch57_begin(CURRENT);
                    let old = host.arch57_begin(LEGACY);
                    files.refresh(&host);
                    assert!(files.git_pending && host.arch57_waiter(CURRENT));
                    assert!(!files.legacy_git_status && !host.arch57_waiter(LEGACY));
                    let (tx, endpoint) = if legacy {
                        host.arch57_finish(cur, Err((404, ABSENT)));
                        files.refresh(&host);
                        assert!(
                            files.legacy_git_status
                                && files.git_pending
                                && host.arch57_waiter(LEGACY)
                        );
                        (old, LEGACY)
                    } else {
                        (cur, CURRENT)
                    };
                    let mut payload = json!({"repository":repository,"entries":[
                        {"path":FILE,"status":"conflict"},{"path":FILE,"status":raw},
                        {"path":"other/gone","status":"deleted"},{"path":"../out","status":"conflict"},
                        {"path":"","status":"modified"},{"path":123},null,{}
                    ]});
                    let last = &mut payload["entries"][1];
                    match raw {
                        "$bool" => last["status"] = json!(false),
                        "$nil" => last["status"] = Value::Null,
                        "$missing" => {
                            last.as_object_mut().unwrap().remove("status");
                        }
                        _ => {}
                    }
                    if legacy {
                        payload["branch"] = json!("test");
                        payload["summary"] = json!({"unused":"legacy"});
                    }
                    let bytes = serde_json::to_vec(&payload).unwrap();
                    host.arch57_finish(tx, Ok(payload));
                    let mut reply = host.deferred_shared_api(endpoint, &[]).unwrap();
                    assert_eq!(Arc::strong_count(&reply), 2);
                    assert!(Arc::get_mut(&mut reply).is_none());
                    let weak = Arc::downgrade(&reply);
                    drop(reply);
                    files.refresh(&host);
                    assert_eq!(files.legacy_git_status, legacy);
                    assert!(!files.git_pending && !host.arch57_waiter(LEGACY));
                    let shared = weak.upgrade().unwrap();
                    assert_eq!(Arc::strong_count(&shared), 2);
                    assert_eq!(serde_json::to_vec(&*shared).unwrap(), bytes);
                    drop(shared);
                    host.invalidate_http_reads();
                    assert!(weak.upgrade().is_none());
                    assert_eq!(files.git.repository, repository);
                    assert_eq!(files.git.files.len(), 2);
                    assert_eq!(files.git.row(FILE, false), RowStatus::Changed(expected));
                    assert_eq!(files.git.row("../out", false), RowStatus::Clean);
                    assert!(files.git.folders.get().is_none());
                    assert_eq!(
                        files.git.first_folder("src"),
                        RowStatus::Folder(Status::Conflict)
                    );
                    assert_eq!(
                        files.git.row("src", true),
                        RowStatus::Folder(Status::Conflict)
                    );
                    assert_eq!(
                        files.git.row("other", true),
                        RowStatus::Folder(Status::Deleted)
                    );
                    let row = |path: &str, label: &str, kind| {
                        files.row(Line::labelled(path.into(), label.into(), 1, kind))
                    };
                    let data = [
                        row(FILE, "Псевдоним", LineKind::File),
                        row("src", "src", LineKind::Folder(false)),
                        row("src", "src", LineKind::Folder(true)),
                        row("other/gone", "gone", LineKind::File),
                        row("missing", "missing", LineKind::File),
                    ];
                    let menu = |action: &str| {
                        data[0]
                            .list("menu")
                            .iter()
                            .any(|e| e.str("action") == action)
                    };
                    assert_eq!(data[0]["label"], "Псевдоним");
                    assert_eq!(
                        data[0]["icon_tone"],
                        expected.map(Status::tone).unwrap_or("default")
                    );
                    assert_eq!(data[1]["icon_tone"], "warning");
                    assert_eq!(data[2]["icon_tone"], "default");
                    assert_eq!(data[3]["icon_tone"], "danger");
                    assert_eq!(menu("diff"), repository);
                    assert_eq!(
                        menu("restore"),
                        repository && matches!(expected, Some(Status::Modified | Status::Deleted))
                    );
                    let projected = serde_json::to_string(&data).unwrap();
                    eprintln!("CASE {projected}");
                    if let Some(first) = prior.as_ref() {
                        assert_eq!(first, &projected);
                    }
                    prior = Some(projected);
                    // Once legacy was established, further refreshes must skip CURRENT.
                    let recent = host.arch57_begin(CURRENT);
                    let older = host.arch57_begin(LEGACY);
                    files.deadline = None;
                    files.refresh(&host);
                    assert_eq!(host.arch57_waiter(CURRENT), !legacy);
                    assert_eq!(host.arch57_waiter(LEGACY), legacy);
                    assert_eq!(files.git.files.len(), 2);
                    host.arch57_finish(
                        if legacy { older } else { recent },
                        Err((404, "session not found")),
                    );
                    files.refresh(&host);
                    assert!(!files.git_pending && files.git.files.is_empty());
                    assert_eq!(files.legacy_git_status, legacy);
                }
            }
        }
    }
}
