// Stand-only: append verbatim to sdk/src/host/tests.rs, outside the product patch.
#[test]
fn arch59_route_lifetime_trace() {
    #[derive(Default)]
    struct Trace;
    impl Extension for Trace {
        fn render(
            &mut self,
            host: &mut Host,
            view: &str,
            surface: Surface,
            argument: Option<&str>,
        ) -> Result {
            host.show(view, json!({"surface":format!("{surface:?}"),"argument":argument,"context":host.current_context}));
            Ok(())
        }
        fn action(&mut self, host: &mut Host, view: &str, action: &str, _: &Value) -> Result {
            host.send(json!({"type":"action_seen","view":view,"sequence":host.sequence(view),"session":host.session}));
            if action == "refuse" {
                bail!("fixture refusal");
            }
            Ok(())
        }
        fn closed(&mut self, host: &mut Host, view: &str) {
            host.send(json!({"type":"closed_seen","view":view,"sequence":host.sequence(view),
                "surface":format!("{:?}",host.surface(view)),"session":host.session,"context":host.current_context}));
        }
    }

    fn send(host: &mut Host, ext: &mut instances::Instances<Trace>, frame: Value) {
        host.handle(ext, frame).unwrap();
        ext.prune(host);
    }
    fn known(host: &Host, kind: &str) -> Vec<Value> {
        host.sent
            .borrow()
            .iter()
            .filter(|f| f.str("type") == kind)
            .cloned()
            .collect()
    }

    for seq in [
        json!(17),
        json!(u64::MAX),
        Value::Null,
        json!("not a number"),
    ] {
        let number = seq.as_u64().unwrap_or(0);
        for hidden in [false, true] {
            for (target, session) in [("same", "/one"), ("other", "/two")] {
                for surface in ["page", "popup", "document"] {
                    let mut h = Host::default();
                    let mut e = instances::Instances::new(Trace);
                    let view = "route/Ж";
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"hello","protocol":4,"features":[content_requests::FEATURE]}),
                    );
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"enable_content_render_ack","nonce":"ready"}),
                    );
                    for (id, path) in [("same", "/one"), ("other", "/two"), ("from", "/one")] {
                        send(
                            &mut h,
                            &mut e,
                            json!({"type":"context","context":id,"session_dir":path}),
                        );
                    }
                    assert!(
                        h.handle(&mut e, json!({"type":"action","view":view,"sequence":900}))
                            .is_err()
                    );
                    assert_eq!(h.sequence(view), 0);
                    let panel = json!({"type":"render","view":view,"surface":"panel","context":"from","session_dir":"/one"});
                    send(&mut h, &mut e, panel.clone());
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"action","action":"fresh","view":view,"sequence":72}),
                    );
                    assert_eq!(h.sequence(view), 72);
                    let mut update = panel.clone();
                    update["hidden"] = json!(hidden);
                    send(&mut h, &mut e, update);
                    assert_eq!(h.poll_views().count(), usize::from(!hidden));
                    assert_eq!(h.has_session_view(|_, _| true), !hidden);
                    assert_eq!(h.sequence(view), 72);
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"action","view":view,"action":"refuse","sequence":seq}),
                    );
                    assert_eq!(known(&h, "action_seen").last().unwrap()["sequence"], number);
                    assert_eq!(h.sequence(view), number);
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"rehost","context":target,"view":view}),
                    );
                    assert_eq!(h.view_session(view), Some(session));
                    assert_eq!(h.sequence(view), number);
                    assert_eq!(h.poll_views().count(), usize::from(!hidden));
                    let closing = known(&h, "closed_seen");
                    assert_eq!(closing.len(), usize::from(target == "other"));
                    if let Some(f) = closing.first() {
                        assert_eq!(f["sequence"], number);
                        assert_eq!(f["context"], "from");
                        assert_eq!(f["session"], "/one");
                    }

                    // A non-panel ignores hidden. The route outlives surface changes.
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"render","view":view,"surface":surface,"argument":"opaque",
                        "hidden":true,"context":target,"session_dir":session}),
                    );
                    assert_eq!(h.poll_views().count(), 1);
                    assert_eq!(h.sequence(view), number);
                    assert_eq!(last(&h)["sequence"], number);
                    if surface == "popup" {
                        h.close_popup_for(view);
                        assert_eq!(last(&h)["context"], target);
                    }
                    // A rejected content render uses its captured sequence, not a new route.
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"render","surface":"content","view":view,
                        "content":{"language":"markdown","source_revision":42},"context":target,
                        "render_request_id":"req","session_dir":session}),
                    );
                    assert_eq!(last(&h)["outcome"], "error");
                    assert_eq!(
                        known(&h, "content_error").last().unwrap()["sequence"],
                        number
                    );
                    assert_eq!(h.surface(view), Surface::parse(surface));

                    // An in-place session change notifies the old owner but is not close.
                    send(
                        &mut h,
                        &mut e,
                        json!({"type":"session_snapshot","context":target,"session_dir":"/next",
                        "state":{},"entries":[]}),
                    );
                    assert_eq!(h.sequence(view), number);
                    assert_eq!(h.view_session(view), Some("/next"));
                    let closed = known(&h, "closed_seen");
                    assert_eq!(closed.last().unwrap()["session"], session);
                    assert_eq!(closed.last().unwrap()["sequence"], number);
                    send(&mut h, &mut e, json!({"type":"close","view":view}));
                    assert_eq!(last(&h)["type"], "closed_seen");
                    assert_eq!(last(&h)["sequence"], number);
                    assert_eq!(last(&h)["session"], "/next");
                    assert_eq!(h.sequence(view), 0);
                    assert!(h.surface(view).is_none());
                    assert!(
                        h.handle(&mut e, json!({"type":"action","view":view,"sequence":900}))
                            .is_err()
                    );
                    send(&mut h, &mut e, panel);
                    assert_eq!(last(&h)["sequence"], 0);
                    assert_eq!(h.poll_views().count(), 1);
                    eprintln!("CASE {}", serde_json::to_string(&*h.sent.borrow()).unwrap());
                }
            }
        }
    }
}
