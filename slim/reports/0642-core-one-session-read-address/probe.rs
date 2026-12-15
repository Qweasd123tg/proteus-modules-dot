#[cfg(unix)]
#[tokio::test]
async fn arch141_read_addresses() {
    use crate::{
        core::SessionStore,
        domain::{new_session_id, new_thread_id},
        model_standard::{CanonicalMessage, MessageRole},
    };
    async fn get(state: &HttpAppState, path: &str, code: StatusCode) -> Bytes {
        let reply = route_request(state.clone(), authed_get_request(path))
            .await
            .unwrap();
        let status = reply.status();
        let mime = reply.headers()[CONTENT_TYPE].clone();
        let body = response_bytes(reply).await;
        assert_eq!(status, code, "{path}: {body:?}");
        assert_eq!(mime, "application/json");
        let _: Value = serde_json::from_slice(&body).unwrap();
        body
    }

    let root = tempfile::tempdir().unwrap();
    let cwd = tempfile::tempdir().unwrap();
    let store = SessionStore::new(
        crate::test_support::storage(std::path::Path::new(".")),
        root.path(),
        cwd.path(),
        new_session_id(),
    )
    .unwrap();
    let messages: Vec<_> = (0..73)
        .map(|i| CanonicalMessage::text(MessageRole::User, format!("тест {i}")))
        .collect();
    store
        .append_history(new_thread_id(), None, &messages)
        .await
        .unwrap();
    let journal = std::fs::read(store.journal_path()).unwrap();
    let config_path = root.path().join("config.toml");
    let server = AgentAppServer::launch_resumed_with_storage(
        crate::test_model::config().into(),
        cwd.path().into(),
        Some(&config_path),
        store.session_dir().into(),
        store.service.clone(),
    )
    .await
    .unwrap();
    let (shutdown, _) = broadcast::channel(1);
    let state = HttpAppState::new(server.clone(), shutdown, test_security()).await;
    let dir = store.session_dir().display().to_string();
    let log = store.journal_path().display().to_string();
    assert_ne!(dir, log);
    let page = get(
        &state,
        &format!("/history/page?session_dir={dir}&limit=3"),
        StatusCode::OK,
    )
    .await;
    let page: Value = serde_json::from_slice(&page).unwrap();
    assert_eq!(page["total"], 73);
    let rev = page["revision"].as_str().unwrap();
    let paths = [
        "/history",
        "/context",
        "/context?view=usage",
        "/conversation",
        "/usage",
        "/usage?source=cache",
        "/usage/latest",
        "/usage/latest?provider=fixture&model=test",
        "/history/page?limit=3&before=51",
        &format!("/history/turns?revision={rev}"),
        "/history/tool-state?name=missing",
    ];
    let aliases = [
        dir.clone(),
        log.clone(),
        dir.replace('/', "%2F"),
        log.replace('/', "%2f"),
    ];
    for live in [true, false] {
        if !live {
            server.shutdown().await;
            drop(
                state
                    .remove_session_server(store.session_dir())
                    .await
                    .unwrap(),
            );
        }
        for (n, path) in paths.iter().enumerate() {
            let sep = if path.contains('?') { '&' } else { '?' };
            let mut first = None;
            for addr in &aliases {
                let uri = format!("{path}{sep}session_dir={addr}");
                let response = get(&state, &uri, StatusCode::OK).await;
                if let Some(ref expected) = first {
                    assert_eq!(&response, expected, "alias mismatch live={live} {uri}");
                } else {
                    first = Some(response);
                }
            }
            println!("OUT|{live}|{n}|aliases=4|200");
            assert_eq!(
                state
                    .server_for_session_dir(store.session_dir())
                    .await
                    .is_some(),
                live
            );
            assert_eq!(std::fs::read(store.journal_path()).unwrap(), journal);
        }
        let routes = [
            "/history",
            "/context",
            "/conversation",
            "/usage",
            "/usage/latest",
            "/history/page",
            "/history/turns",
            "/history/tool-state",
        ];
        for path in routes {
            for suffix in [
                "",
                "?session_dir=",
                "?session_dir=relative",
                "?session_dir=%FF",
                "?session_dir=/one&session_dir=/two",
                "?session_dir=relative&session_dir=/two",
            ] {
                let bytes = get(&state, &format!("{path}{suffix}"), StatusCode::BAD_REQUEST).await;
                println!(
                    "OUT|{live}|{path}{suffix}|400|{}",
                    String::from_utf8_lossy(&bytes)
                );
            }
        }
        for (path, expected) in [
            (
                "/history/page?limit=not-a-number",
                "missing required session_dir",
            ),
            (
                "/history/turns?revision=one&revision=two",
                "missing required session_dir",
            ),
            (
                "/history/tool-state?name=x&name=y",
                "missing required session_dir",
            ),
            ("/usage?source=x", "unsupported usage source"),
            (
                "/usage/latest?provider=x",
                "provider and model must be supplied together",
            ),
        ] {
            let bytes = get(&state, path, StatusCode::BAD_REQUEST).await;
            let body = String::from_utf8_lossy(&bytes);
            assert!(body.contains(expected), "{path} {body}");
            println!("OUT|{live}|{path}|400|{body}");
        }
        assert_eq!(
            state
                .server_for_session_dir(store.session_dir())
                .await
                .is_some(),
            live
        );
        assert_eq!(std::fs::read(store.journal_path()).unwrap(), journal);
    }
}
