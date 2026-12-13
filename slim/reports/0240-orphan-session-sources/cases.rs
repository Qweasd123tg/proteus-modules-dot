
    #[test]
    fn resolving_a_session_checks_the_directory_and_metadata_together() {
        let root = tempfile::tempdir().unwrap();
        let id = SessionId::from_u128(1);
        let legacy = root.path().join(id.to_string());
        let dir = root.path().join("0000000002");
        std::fs::create_dir(&legacy).unwrap();
        std::fs::create_dir(&dir).unwrap();
        let reject = |dir: &Path, reason: &str| {
            let error = resolve_session_identity(dir).unwrap_err();
            assert!(error.to_string().contains(reason), "{error:#}");
        };
        reject(&legacy, "must be a 10-digit id");
        reject(&dir, "requires metadata");
        for (schema, journal, reason) in [
            (3, 1, "unsupported session schema_version 3"),
            (SESSION_SCHEMA_VERSION, 99, "unsupported journal_schema_version 99"),
            (SESSION_SCHEMA_VERSION, JOURNAL_SCHEMA_VERSION, "does not match session"),
        ] {
            let metadata = json!({
                "schema_version": schema,
                "session_id": id,
                "workspace_path": "workspace",
                "journal_schema_version": journal
            });
            std::fs::write(metadata_path(&dir), metadata.to_string()).unwrap();
            reject(&dir, reason);
        }
    }

    #[test]
    fn written_metadata_resolves_under_the_short_directory_name() {
        let root = tempfile::tempdir().unwrap();
        let id = SessionId::from_u128(10_000_000_001);
        let dir = root.path().join(short_session_directory_name(id));
        assert_eq!(dir.file_name().unwrap(), "0000000001");
        std::fs::create_dir(&dir).unwrap();
        ensure_writable_identity(&dir, id, None, root.path(), true).unwrap();
        let identity = resolve_session_identity(&dir).unwrap();
        assert_eq!(identity.session_id, id);
        assert_eq!(identity.parent_session_id, None);
        let metadata: serde_json::Value =
            serde_json::from_slice(&std::fs::read(dir.join(SESSION_METADATA_FILE)).unwrap()).unwrap();
        assert_eq!(metadata["schema_version"], SESSION_SCHEMA_VERSION);
        assert_eq!(metadata["journal_schema_version"], JOURNAL_SCHEMA_VERSION);
    }
