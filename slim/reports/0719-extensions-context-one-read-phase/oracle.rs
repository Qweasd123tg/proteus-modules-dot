
#[cfg(test)]
mod oracle {
    use super::*;
    use proteus_extension::Server;

    #[test]
    fn a_new_hint_keeps_same_origin_error_root_and_deadline_but_selects_its_own_route() {
        for start_compact in [false, true] {
            for (hint, expected) in [
                (None, false),
                (Some(Value::Null), false),
                (Some(json!({"used":null})), false),
                (Some(json!({"used":"3"})), false),
                (Some(json!({"used":-1})), false),
                (Some(json!({"used":0})), true),
                (Some(json!({"used":3.5})), true),
                (Some(json!({"used":400,"max":100})), true),
            ] {
                let mut ctx = Context::default();
                let mut host = Host::default();
                host.session = Some("/fixture".into());
                host.state = hint.map(|value| json!({"context":value}));
                let at = Instant::now() + Duration::from_secs(42);
                let root = Arc::new(json!({"type":"synthetic-error"}));
                let mut previous = seed(None, "previous".to_owned(), Arc::clone(&root), Some(at));
                set_compact(&mut previous, start_compact);
                ctx.read = Some(previous);

                let first = ctx.popup(&host, "left");
                let second = ctx.popup(&host, "right");
                assert!(Arc::ptr_eq(&root, &first) && Arc::ptr_eq(&root, &second));
                assert_eq!(ctx.retry_at(), Some(at));
                assert_eq!(is_compact(ctx.read.as_ref().unwrap()), expected);

                ctx.invalidate(&host, false);
                assert_eq!(ctx.retry_at(), Some(at));
                ctx.release_popup(&host, "left");
                assert_eq!(ctx.retry_at(), Some(at));
                ctx.release_popup(&host, "right");
                assert!(ctx.read.is_none() && ctx.retry_at().is_none());
            }
        }
    }

    #[test]
    fn manual_refresh_and_origin_change_do_not_use_the_previous_error_root() {
        let at = Instant::now()+Duration::from_secs(42);
        let root = Arc::new(json!({"type":"stale-root"}));
        let mut host = Host::default();
        host.session = Some("/fixture".into());
        let old_origin = "unused-origin.fixture".to_owned();
        let mut ctx = Context::default();

        host.server = Some(Server {origin:old_origin.clone(), token:"not-used".into()});
        ctx.read = Some(seed(Some(old_origin.clone()), String::new(), Arc::clone(&root), Some(at)));
        assert!(Arc::ptr_eq(&ctx.popup(&host,"left"), &root));
        ctx.invalidate(&host,true);
        assert!(ctx.retry_at().is_none() && ctx.read.is_none());

        // The current host has no origin at all. The failure is local, before any network.
        host.server = None;
        ctx.read = Some(seed(Some(old_origin), String::new(), Arc::clone(&root), Some(at)));
        assert!(!Arc::ptr_eq(&ctx.popup(&host,"left"), &root));
        assert_ne!(ctx.retry_at(), Some(at));
        assert!(ctx.read.as_ref().unwrap().origin.is_none());
    }

    #[test]
    fn ready_root_is_reused_until_the_same_session_is_invalidated() {
        let root = Arc::new(json!({"type":"confirmed-root"}));
        let mut host = Host::default();
        host.session = Some("/fixture".into());
        let mut ctx = Context::default();
        ctx.read = Some(seed(None, String::new(), Arc::clone(&root), None));
        assert!(Arc::ptr_eq(&ctx.popup(&host,"left"), &root));
        assert!(ctx.retry_at().is_none());
        ctx.invalidate(&host,false);
        assert!(ctx.read.is_none());
    }

    // The driver appends one representation adapter here.
}
