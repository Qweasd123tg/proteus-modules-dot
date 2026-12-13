// HOST-ONLY FIXTURE: appended to a temporary copy of Git's main.rs.
// Never starts Git, contacts a server or executes an action from a widget.
#[cfg(test)]
mod arch54 {
    use super::*;
    use proteus_extension::HttpPending;

    fn receive(git: &mut Git, host: &mut Host, raw: &Value) {
        let tx = host.arch54_begin();
        assert!(git.branch_snapshot(host).err().unwrap().is::<HttpPending>());
        assert!(host.arch54_unscoped_waiter());
        host.arch54_finish(tx, Some(raw.clone()));
        let mut entry = host
            .deferred_shared_api("/workspace/branches", &[])
            .unwrap();
        assert_eq!(Arc::strong_count(&entry), 2);
        assert_eq!(Arc::weak_count(&entry), 0);
        assert!(Arc::get_mut(&mut entry).is_none());
        drop(entry); // Only the real cache owns a clone during projection.
        git.branch_snapshot(host).unwrap();
        let entry = host
            .deferred_shared_api("/workspace/branches", &[])
            .unwrap();
        assert_eq!(Arc::strong_count(&entry), 2);
        assert_eq!(&*entry, raw);
        let weak = Arc::downgrade(&entry);
        drop(entry);
        host.invalidate_http_reads();
        assert!(weak.upgrade().is_none());
    }

    fn view(git: &mut Git, host: &Host, current: Option<&str>, expected: &[&str], cut: bool) {
        let snapshot = git.branches.as_ref().unwrap();
        assert_eq!(snapshot.current.as_deref(), current);
        assert_eq!(snapshot.names.as_slice(), expected);
        assert_eq!(snapshot.truncated, cut);
        let original = snapshot.names.as_ptr();
        let deadline = snapshot.refresh_at;
        let changes = Arc::clone(&git.changes);
        // No SDK response exists any more. The panel and picker must use
        // the saved projection without reading the worktree or another GET.
        let menu = git.branch_menu(host, &changes).unwrap();
        let picker = git.branch_picker(host).unwrap();
        let opts = picker
            .list("children")
            .iter()
            .find(|node| node.str("type") == "picker")
            .unwrap()
            .list("options");
        let items: Vec<_> = menu
            .list("items")
            .iter()
            .filter(|row| row.str("action") == "checkout")
            .collect();
        assert_eq!(opts.len(), expected.len());
        assert_eq!(items.len(), expected.len().min(60));
        for (index, &name) in expected.iter().enumerate() {
            for row in std::iter::once(&opts[index]).chain(items.get(index).copied()) {
                assert_eq!(row.get("value").and_then(Value::as_str), Some(name));
                assert_eq!(row.get("label").and_then(Value::as_str), Some(name));
                assert_eq!(
                    row.get("selected").and_then(Value::as_bool),
                    Some(current == Some(name))
                );
            }
        }
        let after = git.branch_snapshot(host).unwrap();
        assert_eq!(after.names.as_ptr(), original);
        assert_eq!(after.refresh_at, deadline);
        eprintln!("CASE {}", json!([current, expected, cut, menu, picker]));
    }

    #[test]
    fn cache_to_menu_picker_and_release() {
        let mut count = 0;
        let rows = json!([{"name":"topic","upstream":"unused","last_commit_summary":"not retained"},
            {"name":"папка/β"},{"name":"topic"},{"name":"badge"},{"name":"detail"},
            {"name":""},{"name":null},{"name":7},{"name":{}},{"x":true},false,null,["bad"],"string"]);
        let row_names = [
            "topic",
            "папка/β",
            "topic",
            "badge",
            "detail",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
        ];
        for context in 0..4 {
            let (base, badge, expected_default) = match context {
                0 => (json!({"branch":"detail"}), None, Some("detail")),
                1 => (
                    json!({"branch":"stale"}),
                    Some(json!({"branch":"badge"})),
                    Some("badge"),
                ),
                2 => (
                    json!({"branch":"stale"}),
                    Some(json!({"branch":null,"detached_head":"abc123"})),
                    None,
                ),
                _ => (json!({"branch":null,"detached_head":"abc123"}), None, None),
            };
            for (field, current) in [
                (None, expected_default),
                (Some(Value::Null), None),
                (Some(json!(false)), None),
                (Some(json!("")), None),
                (Some(json!("topic")), Some("topic")),
                (Some(json!("папка/β")), Some("папка/β")),
                (Some(json!("not-listed")), Some("not-listed")),
            ] {
                for (branch_field, expected) in [
                    (None, &[][..]),
                    (Some(Value::Null), &[][..]),
                    (Some(json!(false)), &[][..]),
                    (Some(json!({})), &[][..]),
                    (Some(json!([])), &[][..]),
                    (Some(rows.clone()), row_names.as_slice()),
                ] {
                    for cut in [json!(false), json!(true), json!("true")] {
                        let mut git = Git::default();
                        git.update(base.clone());
                        git.badge_summary = badge.as_ref().map(BadgeSummary::from_changes);
                        let mut host = Host::default();
                        let mut raw = json!({"truncated":cut});
                        if let Some(item) = &field {
                            raw["current"] = item.clone();
                        }
                        if let Some(item) = &branch_field {
                            raw["branches"] = item.clone();
                        }
                        receive(&mut git, &mut host, &raw);
                        view(&mut git, &host, current, expected, cut == json!(true));
                        count += 1;
                    }
                }
            }
        }
        assert_eq!(count, 504);
    }

    #[test]
    fn chooser_limit_and_missing_inventory() {
        let mut git = Git::default();
        let mut host = Host::default();
        for raw in [Value::Null, json!([]), json!(false), json!("x")] {
            git.invalidate_refs();
            receive(&mut git, &mut host, &raw);
            view(&mut git, &host, None, &[], false);
        }
        for n in [59, 60, 61, 127] {
            let labels: Vec<_> = (0..n).map(|i| format!("β/{i}")).collect();
            let names: Vec<_> = labels.iter().map(String::as_str).collect();
            let branches: Vec<_> = labels.iter().map(|item| json!({"name":item})).collect();
            let raw = json!({"branches":branches,"current":labels[n-1],"truncated":true});
            git.invalidate_refs();
            receive(&mut git, &mut host, &raw);
            view(&mut git, &host, Some(names[n - 1]), &names, true);
        }
    }

    #[test]
    fn pending_error_retry_deadline_and_revision_change() {
        let mut git = Git::default();
        git.update(json!({"branch":"main","refs_revision":"r1","head":{"short":"abc"}}));
        let mut host = Host::default();
        let tx = host.arch54_begin();
        assert!(
            git.branch_snapshot(&host)
                .err()
                .unwrap()
                .is::<HttpPending>()
        );
        host.arch54_finish(tx, None);
        let error = git.branch_snapshot(&host).err().unwrap();
        assert_eq!(error.downcast_ref::<ApiError>().unwrap().status, 503);
        assert!(git.branches.is_none());
        host.invalidate_http_reads();
        receive(&mut git, &mut host, &json!({"branches":[{"name":"main"}]}));
        view(&mut git, &host, Some("main"), &["main"], false);
        git.branches.as_mut().unwrap().refresh_at = Instant::now();
        receive(
            &mut git,
            &mut host,
            &json!({"branches":[{"name":"new"}],"current":"new"}),
        );
        view(&mut git, &host, Some("new"), &["new"], false);
        let same = json!({"branch":"main","refs_revision":"r1","head":{"short":"abc"}});
        git.update(same);
        assert!(git.branches.is_some());
        git.update(json!({"branch":"main","refs_revision":"r2","head":{"short":"abc"}}));
        assert!(git.branches.is_none());
        receive(
            &mut git,
            &mut host,
            &json!({"branches":[{"name":"main"}],"current":null}),
        );
        view(&mut git, &host, None, &["main"], false);
    }
}
