// Probe appended only to a temporary Files package.
#[cfg(test)]
mod arch53 {
    use super::*;
    use proteus_extension::{ApiError, HttpPending};

    fn endpoint(mode: &str) -> &'static str {
        if mode == "diff" {
            "/workspace/diff"
        } else {
            "/workspace/file"
        }
    }

    fn seed(host: &mut Host, path: &str, mode: &str, raw: &Value) {
        let tx = host.arch53_begin(endpoint(mode), path);
        host.arch53_finish(tx, Some(raw.clone()));
        let mut ready = host
            .deferred_shared_api(endpoint(mode), &[("path", path)])
            .unwrap();
        assert_eq!(Arc::strong_count(&ready), 2);
        assert_eq!(Arc::weak_count(&ready), 0);
        assert!(Arc::get_mut(&mut ready).is_none());
        assert_eq!(*ready, *raw);
    }

    fn release(host: &Host, path: &str, mode: &str, raw: &Value) {
        let ready = host
            .deferred_shared_api(endpoint(mode), &[("path", path)])
            .unwrap();
        assert_eq!(Arc::strong_count(&ready), 2);
        assert_eq!(*ready, *raw);
        let weak = Arc::downgrade(&ready);
        drop(ready);
        host.invalidate_http_reads();
        assert!(weak.upgrade().is_none());
    }

    fn wire(value: &Value) {
        eprintln!("CASE {}", serde_json::to_string(value).unwrap());
    }

    #[test]
    fn cached_preview_matches_single_input_without_retaining_snapshot() {
        let mut host = Host::default();
        host.session = Some("fixture53".into());
        let mut count = 0;
        let data = [
            None,
            Some(Value::Null),
            Some(json!(false)),
            Some(json!(42)),
            Some(json!([])),
            Some(json!({})),
            Some(json!("")),
            Some(json!("обычный текст")),
            Some(json!("λ🚀 # \n \t \" \\ \u{0000}")),
            Some(json!("x".repeat(16384))),
        ];
        for path in ["src/main.rs", "manual.md", "папка/тест.MARKDOWN", "README"] {
            for mode in ["file", "source", "diff", "legacy"] {
                let field = if mode == "diff" { "patch" } else { "text" };
                let mut docs = Documents::default();
                let mut previous: Option<Arc<Value>> = None;
                for kind in ["text", "binary", "too_large", "unavailable", "other"] {
                    for source in &data {
                        let mut raw = json!({"kind":kind,"unused":[{"meta":123}]});
                        raw[if field == "patch" { "text" } else { "patch" }] = json!("wrong field");
                        if let Some(value) = source {
                            raw[field] = value.clone();
                        }
                        seed(&mut host, path, mode, &raw);
                        if let Some(saved) = docs.0.get_mut(mode).and_then(|m| m.get_mut(path)) {
                            saved.checked = Instant::now() - crate::POLL;
                        }
                        host.active_document = Some(json!(path));
                        let got = docs.body(&host, path, mode).unwrap();
                        release(&host, path, mode, &raw);
                        #[cfg(not(arch53candidate))]
                        let lone = preview_body(Arc::new(raw.clone()), path, mode);
                        #[cfg(arch53candidate)]
                        let lone = preview_body(&raw, path, mode);
                        assert_eq!(*got, lone);
                        if let Some(last) = previous.take() {
                            assert_eq!(Arc::ptr_eq(&got, &last), *last == *got);
                        }
                        if let Some(Value::String(src)) = source {
                            if mode == "diff" && src.is_empty() {
                                assert_eq!(*got, muted("Изменений нет"));
                            } else {
                                let dst = match got.str("type") {
                                    "code" => "text",
                                    "content" => "source",
                                    "diff" => "patch",
                                    _ => panic!(),
                                };
                                let Value::String(visible) = &got[dst] else {
                                    panic!()
                                };
                                assert_eq!(visible, src);
                                assert_eq!(visible.capacity(), visible.len());
                            }
                        }
                        wire(&got);
                        previous = Some(got);
                        count += 1;
                    }
                }
            }
        }
        assert_eq!(count, 800);
    }

    // Stand-in for the sole TCP test: preserve its checks and show that a
    // hidden consumer doesn't even subscribe to the outstanding SDK read.
    #[test]
    fn hidden_then_active_same_error_changed_and_lazy_sibling() {
        let path = "shared.rs";
        for mode in ["file", "diff"] {
            let field = if mode == "diff" { "patch" } else { "text" };
            let mut host = Host::default();
            host.session = Some("fixture53".into());
            host.active_document = Some(json!(path));
            let mut docs = Documents::default();
            let raw = json!({field:"OLD!"});
            seed(&mut host, path, mode, &raw);
            let old = docs.body(&host, path, mode).unwrap();
            assert_eq!(old[field], "OLD!");
            release(&host, path, mode, &raw);
            let expiry = Instant::now() - crate::POLL;
            docs.0.get_mut(mode).unwrap().get_mut(path).unwrap().checked = expiry;
            let tx = host.arch53_begin(endpoint(mode), path);
            host.active_document = Some(json!("another.rs"));
            assert!(Arc::ptr_eq(&old, &docs.body(&host, path, mode).unwrap()));
            assert!(!host.arch53_unscoped_waiter());
            assert_eq!(docs.get(path, mode).unwrap().checked, expiry);
            host.active_document = Some(json!(path));
            assert!(
                docs.body(&host, path, mode)
                    .unwrap_err()
                    .is::<HttpPending>()
            );
            assert!(host.arch53_unscoped_waiter());
            host.arch53_finish(tx, Some(raw.clone()));
            let same = docs.body(&host, path, mode).unwrap();
            assert!(Arc::ptr_eq(&old, &same));
            assert!(docs.get(path, mode).unwrap().checked > expiry);
            release(&host, path, mode, &raw);
            docs.0.get_mut(mode).unwrap().get_mut(path).unwrap().checked = expiry;
            let tx = host.arch53_begin(endpoint(mode), path);
            host.arch53_finish(tx, None);
            let error = docs.body(&host, path, mode).unwrap_err();
            assert_eq!(error.downcast_ref::<ApiError>().unwrap().status, 503);
            let retained = docs.get(path, mode).unwrap();
            assert!(Arc::ptr_eq(&old, &retained.body));
            assert_eq!(retained.checked, expiry);
            host.invalidate_http_reads();
            let changed = json!({field:"NEW!"});
            seed(&mut host, path, mode, &changed);
            let new = docs.body(&host, path, mode).unwrap();
            assert_eq!(new[field], "NEW!");
            assert!(!Arc::ptr_eq(&old, &new));
            release(&host, path, mode, &changed);
            // A pending next read is not touched by the sibling.
            let _pending = host.arch53_begin(endpoint(mode), path);
            assert!(Arc::ptr_eq(&new, &docs.body(&host, path, mode).unwrap()));
            assert!(!host.arch53_unscoped_waiter());
            wire(&json!([&*old, &*same, &*new, error.to_string()]));
        }
    }

    #[test]
    fn markdown_switch_reuses_bytes_not_poll_deadline() {
        for path in ["note.md", "текст.MARKDOWN"] {
            for (first, second) in [("file", "source"), ("source", "file")] {
                let mut host = Host::default();
                let mut docs = Documents::default();
                host.session = Some("fixture53".into());
                host.active_document = Some(json!(path));
                let raw = json!({"text":"# Заголовок 🏠", "patch":"not used"});
                seed(&mut host, path, first, &raw);
                let original = docs.body(&host, path, first).unwrap();
                release(&host, path, first, &raw);
                let checked = docs.get(path, first).unwrap().checked;
                let _pending = host.arch53_begin(endpoint(first), path);
                let switched = docs.body(&host, path, second).unwrap();
                assert_eq!(docs.get(path, second).unwrap().checked, checked);
                assert!(docs.get(path, first).is_none());
                let restored = docs.body(&host, path, first).unwrap();
                assert_eq!(docs.get(path, first).unwrap().checked, checked);
                assert_eq!(restored, original);
                assert!(docs.get(path, second).is_none());
                assert!(!host.arch53_unscoped_waiter());
                wire(&json!([&*original, &*switched, &*restored]));
            }
        }
    }

    #[test]
    fn addressed_views_share_until_last_close_then_reacquire_on_reopen() {
        let mut files = Files::default();
        let mut host = Host::default();
        let path = "shared.rs";
        let raw = json!({"text":"same document","extra":"not a widget"});
        for window in ["left", "right"] {
            host.arch53_message(
                &mut files,
                json!({"type":"context","context":window,"session_dir":"fixture53"}),
            );
            host.active_document = Some(json!(path));
        }
        files.deadline = Some(Instant::now() + std::time::Duration::from_secs(60));
        let open = |host: &mut Host, files: &mut Files, name: &str| {
            host.arch53_message(
                files,
                json!({"type":"render","context":name,"session_dir":"fixture53",
                "surface":"document","view":name,"argument":path}),
            );
        };
        let close = |host: &mut Host, files: &mut Files, name: &str| {
            host.arch53_message(files, json!({"type":"close","view":name}));
        };
        seed(&mut host, path, "file", &raw);
        open(&mut host, &mut files, "left");
        let original = host.arch53_body("left");
        release(&host, path, "file", &raw);
        open(&mut host, &mut files, "right");
        assert!(original.ptr_eq(&host.arch53_body("right")));
        host.arch53_poll(&mut files, "left"); // unchanged: no frame
        files
            .documents
            .0
            .get_mut("file")
            .unwrap()
            .get_mut(path)
            .unwrap()
            .checked = Instant::now() - crate::POLL;
        let tx = host.arch53_begin(endpoint("file"), path);
        host.arch53_poll(&mut files, "left"); // still waiting: no frame
        assert!(original.ptr_eq(&host.arch53_body("left")));
        open(&mut host, &mut files, "left"); // explicit demand: loading
        assert!(!original.ptr_eq(&host.arch53_body("left")));
        assert!(original.ptr_eq(&host.arch53_body("right")));
        host.arch53_finish(tx, Some(raw.clone()));
        host.arch53_poll(&mut files, "left"); // restore
        assert!(original.ptr_eq(&host.arch53_body("left")));
        release(&host, path, "file", &raw);
        host.arch53_poll(&mut files, "right"); // unchanged: no frame
        close(&mut host, &mut files, "left");
        assert!(original.upgrade().is_some());
        open(&mut host, &mut files, "left"); // shared with live sibling
        assert!(original.ptr_eq(&host.arch53_body("left")));
        close(&mut host, &mut files, "right");
        close(&mut host, &mut files, "left");
        assert!(original.upgrade().is_none());
        assert!(files.documents.get(path, "file").is_none());
        seed(&mut host, path, "file", &raw);
        open(&mut host, &mut files, "left"); // last owner was released: new body
        release(&host, path, "file", &raw);
        let fresh = host.arch53_body("left");
        assert!(!fresh.ptr_eq(&original));
        assert_eq!(fresh.upgrade().unwrap()["text"], "same document");
        close(&mut host, &mut files, "left");
        assert!(fresh.upgrade().is_none());
    }
}
