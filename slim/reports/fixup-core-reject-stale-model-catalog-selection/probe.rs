// Append to the disposable Core crate's app_server/http/tests/config_loading.rs.
async fn arch143_setting(state: HttpAppState, session: PathBuf, id: &str, value: Value) -> Value {
    let response = route_request(
        state,
        authed_json_request(
            "/session/setting?catalog=local",
            json!({"session_dir":session,"id":"choose","setting":{"id":id, "value":value}}),
        ),
    )
    .await
    .unwrap();
    assert_eq!(response.status(), StatusCode::OK);
    let reply: Value = serde_json::from_slice(&response_bytes(response).await).unwrap();
    assert_eq!(reply["id"], "choose");
    reply
}

async fn arch143_state(server: &AppServerHandle, root: &std::path::Path) -> Value {
    let store = server.runtime.session_store().unwrap();
    let mut files = vec![];
    for entry in std::fs::read_dir(root.join("model-selections"))
        .into_iter()
        .flatten()
    {
        let path = entry.unwrap().path();
        if path.is_file() {
            files.push((
                path.file_name().unwrap().to_owned(),
                std::fs::read(&path).unwrap(),
            ));
        }
    }
    files.sort();
    let mut docs = vec![];
    for key in ["model-selection.json", "model-configuration.json"] {
        docs.push(
            store
                .read_metadata_document(key)
                .await
                .unwrap()
                .map(|d| (d.etag, d.value)),
        );
    }
    json!({
        "model":server.runtime.model_ref().await,
        "reasoning":server.runtime.reasoning().await,
        "docs": docs, "files": files, "epoch":server.runtime.module_epoch().await.as_u64()
    })
}

#[tokio::test]
async fn arch143_choose() {
    for scenario in [
        "collision",
        "absent",
        "hidden_other",
        "no_change",
        "own_change",
        "invalid",
        "hidden",
        "hidden_active",
        "explicit",
        "warm",
        "control_warm",
    ] {
        let root = tempfile::tempdir().unwrap();
        let cwd = tempfile::tempdir().unwrap();
        let marker = root.path().join("started-a");
        let release = root.path().join("ready-a");
        let b_marker = root.path().join("started-b");
        let b_release = root.path().join("ready-b");
        std::fs::write(&b_release, "ready").unwrap();
        let mut fixture = catalog_fixture(&marker, &release);
        fixture["module_config"]["model"]["external"]["descriptor"]["capabilities"] =
            json!(ModelCapabilities::basic_text_and_tools().with_reasoning_config(true));
        fixture["providers"]["peer"] = json!({"provider":"peer","model":"initial"});
        fixture["components"]["independent"]["exports"]["model"]["peer"] = json!({});
        let mut b = fixture["module_config"]["model"]["external"].clone();
        b["catalog_marker"] = json!(b_marker);
        b["catalog_release"] = json!(b_release);
        b["catalog"]["models"][0]["id"] = json!("initial");
        let mut shared = b["catalog"]["models"][0].clone();
        shared["id"] = json!("shared");
        shared["hidden"] = json!(scenario == "hidden_other");
        if scenario != "absent" {
            b["catalog"]["models"]
                .as_array_mut()
                .unwrap()
                .push(shared.clone());
        }
        fixture["module_config"]["model"]["peer"] = b;
        shared["hidden"] = json!(scenario == "hidden");
        let rows = fixture["module_config"]["model"]["external"]["catalog"]["models"]
            .as_array_mut()
            .unwrap();
        rows[0]["hidden"] = json!(scenario == "hidden_active");
        rows.push(shared);
        let mut config: AppConfig = serde_json::from_value(fixture).unwrap();
        crate::test_support::storage_config(&mut config);
        let profile = root.path().join("agent.json");
        let original = serde_json::to_vec_pretty(&config).unwrap();
        std::fs::write(&profile, &original).unwrap();
        let server = AgentAppServer::launch(config.clone(), cwd.path().into(), Some(&profile))
            .await
            .unwrap();
        // An invalid choice must not create a persistence document. Ensure the
        // session itself is resumable independently of the outcome.
        server
            .runtime
            .session_store()
            .unwrap()
            .append_history(
                crate::domain::new_thread_id(),
                None,
                &[crate::model_standard::CanonicalMessage::text(
                    crate::model_standard::MessageRole::User,
                    "synthetic durable history",
                )],
            )
            .await
            .unwrap();
        let session = server.session_dir_path().unwrap();
        let (shutdown, _) = broadcast::channel(1);
        let state = HttpAppState::new(server.clone(), shutdown, test_security()).await;
        assert!(!marker.exists() && !b_marker.exists());
        let cold = !matches!(
            scenario,
            "explicit" | "warm" | "control_warm" | "hidden_active"
        );
        let switch = matches!(
            scenario,
            "collision" | "absent" | "hidden_other" | "explicit" | "warm"
        );
        let value = match scenario {
            "explicit" => json!({"provider":"external", "model":"shared"}),
            "invalid" => json!("absent"),
            "hidden_active" => json!("selected"),
            _ => json!("shared"),
        };
        if !cold {
            std::fs::write(&release, "ready").unwrap();
            assert!(!server.session_settings().await.is_empty());
            assert!(marker.exists());
            std::fs::remove_file(&marker).unwrap();
        }
        let apply_b = || {
            arch143_setting(
                state.clone(),
                session.clone(),
                "model",
                json!({"provider":"peer","model":"initial"}),
            )
        };
        let apply_a = arch143_setting(state.clone(), session.clone(), "model", value);
        tokio::pin!(apply_a);
        if cold {
            tokio::select! {
                early=&mut apply_a=>panic!("{scenario} early: {early}"),
                wait=tokio::time::timeout(Duration::from_secs(6),async {
                    while !marker.exists(){tokio::time::sleep(Duration::from_millis(2)).await;}
                })=>wait.expect("waiting for A catalog"),
            }
            std::fs::write(&release, "ready").unwrap();
            if switch {
                let applied = apply_b().await;
                assert_eq!(applied["ok"], true, "{scenario}: {applied}");
            } else if scenario == "own_change" {
                let applied = arch143_setting(
                    state.clone(),
                    session.clone(),
                    "model",
                    json!({"provider":"external","model":"selected"}),
                )
                .await;
                assert_eq!(applied["ok"], true, "{scenario}: {applied}");
            }
        } else if switch {
            let guard = server.settings_transition.lock().await;
            let b = tokio::spawn(apply_b());
            tokio::time::timeout(Duration::from_secs(5), async {
                while server.runs.try_lock().is_ok() {
                    tokio::task::yield_now().await;
                }
            })
            .await
            .unwrap();
            assert!(futures_util::poll!(apply_a.as_mut()).is_pending());
            drop(guard);
            let applied = b.await.unwrap();
            assert_eq!(applied["ok"], true, "{scenario}: {applied}");
        }
        let before = arch143_state(&server, root.path()).await;
        assert_eq!(
            before["model"]["provider"],
            if switch { "peer" } else { "external" }
        );
        assert!(
            !b_marker.exists(),
            "unexpected B discovery before late choice"
        );
        let output = apply_a.await;
        let after = arch143_state(&server, root.path()).await;
        let accepted = output["ok"].as_bool().unwrap();
        let changed = before != after;
        eprintln!(
            "case={scenario} ok={accepted} model={} effort={} error={}",
            after["model"], after["reasoning"]["effort"], output["error"]
        );
        if accepted {
            assert_eq!(
                output["output"]["config"]["model"]["name"],
                after["model"]["model"]
            );
            assert_eq!(
                output["output"]["config"]["model"]["provider"],
                after["model"]["provider"]
            );
        } else {
            assert_eq!(before, after);
        }
        if matches!(
            scenario,
            "invalid" | "hidden" | "explicit" | "warm" | "absent"
        ) {
            assert!(!accepted, "{scenario}");
        }
        if matches!(
            scenario,
            "no_change" | "control_warm" | "hidden_active" | "own_change"
        ) {
            assert!(accepted, "{scenario} {output}");
        }
        if switch {
            assert_eq!(before["model"]["model"], "initial");
            assert_eq!(before["files"].as_array().unwrap().len(), 1);
            assert!(!before["docs"][1].is_null());
            if accepted {
                assert_ne!(before["files"], after["files"]);
                assert_ne!(before["docs"][1], after["docs"][1]);
                assert_eq!(after["model"]["model"], "shared");
            }
        }
        if matches!(scenario, "no_change" | "own_change") {
            assert_eq!(after["reasoning"]["effort"], "high");
        }
        assert_eq!(std::fs::read(&profile).unwrap(), original);
        let b_queried = b_marker.exists();
        let a_queried = marker.exists();
        shutdown_test_servers(&state).await;
        let resumed = AgentAppServer::launch_resumed(
            config,
            cwd.path().into(),
            Some(&profile),
            session.clone(),
        )
        .await
        .unwrap();
        let saved = arch143_state(&resumed, root.path()).await;
        assert_eq!(saved["model"], after["model"], "{scenario}");
        assert_eq!(saved["reasoning"], after["reasoning"], "{scenario}");
        println!(
            "OUT|{scenario}|ok={accepted}|changed={changed}|{}|{}|{}|a={}|b={}",
            after["model"], after["reasoning"], output["error"], a_queried, b_queried
        );
        resumed.shutdown().await;
    }
}
