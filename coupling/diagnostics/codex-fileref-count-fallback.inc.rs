
#[test]
fn w93_file_ref_compaction_fallback_and_supplied_estimates_preserve_messages_without_host() {
    use std::path::PathBuf;
    let messages = vec![CanonicalMessage::new(
        MessageRole::User,
        vec![
            ContentPart::Text { text: String::new() },
            ContentPart::FileRef {
                path: PathBuf::from("/fixture/f.txt"),
                content: Some("x".repeat(1024 * 1024)),
            },
            ContentPart::FileRef {
                path: PathBuf::from("ignored"),
                content: None,
            },
            ContentPart::Text { text: "ф".into() },
        ],
    )];
    // bytes of path + ":\n" + file body + one join + Cyrillic two-byte text
    let expected_fallback = (14u32 + 2 + 1024 * 1024 + 1 + 2).div_ceil(4);
    for estimate in [None, Some(13)] {
        let mut host = TestHost::unavailable();
        let req = TestInput::new(request(messages.clone()))
            .with_config(json!({ "trigger_tokens": 10_000_000 }))
            .with_token_estimate(estimate);
        let out = compact_with_host(req, &mut host);
        assert!(!out.changed);
        assert_eq!(out.messages, messages);
        assert_eq!(out.skipped_reason.as_deref(), Some("below_trigger_threshold"));
        assert_eq!(out.token_estimate, Some(estimate.unwrap_or(expected_fallback)));
        assert_eq!(out.original_token_estimate, out.token_estimate);
        assert!(host.requests.lock().unwrap().is_empty());
        assert!(host.estimate_requests.lock().unwrap().is_empty());
    }
}
