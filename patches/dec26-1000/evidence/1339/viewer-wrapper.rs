use std::sync::Arc;
fn load_while_owned<T>(
    alive: &std::sync::Weak<()>,
    read: impl FnOnce() -> anyhow::Result<Vec<u8>>,
    decode: impl FnOnce(Vec<u8>) -> anyhow::Result<T>,
) -> Option<anyhow::Result<T>> {
    if alive.strong_count() == 0 {
        return None;
    }
    let bytes = read();
    if alive.strong_count() == 0 {
        return None;
    }
    let result = bytes.and_then(decode);
    (alive.strong_count() != 0).then_some(result)
}

#[::core::prelude::v1::test]
    fn viewer_admission_checks_ownership_before_and_after_read() {
        let owner = Arc::new(());
        let alive = Arc::downgrade(&owner);
        let result = load_while_owned::<()>(
            &alive,
            || {
                drop(owner);
                Ok(vec![1, 2, 3])
            },
            |_| panic!("closed viewer must not decode"),
        );
        assert!(result.is_none());
        assert!(
            load_while_owned::<()>(
                &alive,
                || panic!("closed viewer must not read"),
                |_| panic!("closed viewer must not decode"),
            )
            .is_none()
        );

        let owner = Arc::new(());
        let alive = Arc::downgrade(&owner);
        let result = load_while_owned(&alive, || Ok(vec![1, 2, 3]), Ok);
        assert_eq!(result.unwrap().unwrap(), [1, 2, 3]);
        let result = load_while_owned::<()>(
            &alive,
            || Err(anyhow::anyhow!("read error")),
            |_| panic!("failed read must not decode"),
        );
        assert_eq!(result.unwrap().unwrap_err().to_string(), "read error");
        let result = load_while_owned::<()>(
            &alive,
            || Ok(vec![1]),
            |_| Err(anyhow::anyhow!("decoder error")),
        );
        assert_eq!(result.unwrap().unwrap_err().to_string(), "decoder error");
        drop(owner);
    }

    #[::core::prelude::v1::test]
    fn viewer_drops_an_error_from_a_decoder_after_its_owner_closes() {
        let owner = Arc::new(());
        let alive = Arc::downgrade(&owner);
        let result = load_while_owned::<()>(
            &alive,
            || Ok(vec![1]),
            |_| {
                drop(owner);
                Err(anyhow::anyhow!("cancelled"))
            },
        );
        assert!(result.is_none());
    }

    