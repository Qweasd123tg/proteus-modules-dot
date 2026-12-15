// Append only in a disposable checkout, to app_server/session_selection/tests.rs.
#[tokio::test]
async fn arch142_preference_commit_matrix() {
    use crate::domain::{BehaviorModeDefinition, PermissionMode};
    use serde_json::json;

    // Intervene after the real session write, before opening the profile file.
    // Same-value replacement matters: an equal payload is NOT ownership.
    for existing in [false, true] {
        for reject in [false, true] {
            for rival in ["none", "different", "same"] {
                let root = tempfile::tempdir().unwrap();
                let cwd = tempfile::tempdir().unwrap();
                let server = launch(root.path(), cwd.path()).await;
                let store = server.runtime.session_store().unwrap();
                if existing {
                    server.set_model_name("before".into()).await.unwrap();
                }
                let old = store.read_metadata_document(FILE).await.unwrap();
                assert_eq!(old.is_some(), existing);
                let active = server.runtime.model_ref().await;
                let last = last_path(
                    &crate::test_model::config(),
                    &root.path().join("config.toml"),
                )
                .unwrap();
                let locks = last.parent().unwrap().join(".locks");
                std::fs::create_dir_all(&locks).unwrap();
                let gate = std::fs::File::create(locks.join(last.file_name().unwrap())).unwrap();
                gate.lock().unwrap();
                let peer = server.clone();
                let setter = tokio::spawn(async move { peer.set_model_name("after".into()).await });
                let observe = async {
                    loop {
                        if let Some(doc) = store.read_metadata_document(FILE).await.unwrap()
                            && doc.value["model"]["model"] == "after"
                        {
                            break doc;
                        }
                        tokio::task::yield_now().await;
                    }
                };
                let owned = tokio::time::timeout(std::time::Duration::from_secs(6), observe)
                    .await
                    .expect("missing model write before last profile lock");
                // Corrupt only after profile_effort has finished its initial read.
                if reject {
                    std::fs::write(&last, b"{").unwrap();
                }
                let foreign = match rival {
                    "none" => None,
                    _ => {
                        let mut value = owned.value.clone();
                        if rival == "different" {
                            value["model"]["model"] = json!("rival");
                        }
                        store.write_metadata(FILE, value).await.unwrap();
                        let doc = store.read_metadata_document(FILE).await.unwrap().unwrap();
                        assert_ne!(doc.etag, owned.etag);
                        Some(doc)
                    }
                };
                drop(gate);
                let result = setter.await.unwrap();
                assert_eq!(result.is_err(), reject);
                let final_value = store.read_metadata_document(FILE).await.unwrap();
                let status = result
                    .err()
                    .map(|e| format!("{e:#}").replace(&last.display().to_string(), "<last>"))
                    .unwrap_or_default();
                if reject {
                    assert!(status.contains("invalid selection <last>"), "{status}");
                    assert_eq!(
                        status.contains("session selection rollback also failed:"),
                        foreign.is_some(),
                        "{status}"
                    );
                    assert_eq!(server.runtime.model_ref().await, active);
                    assert_eq!(std::fs::read(&last).unwrap(), b"{");
                } else {
                    assert_eq!(server.runtime.model_ref().await.unwrap().model, "after");
                    let saved: Selection =
                        serde_json::from_slice(&std::fs::read(&last).unwrap()).unwrap();
                    assert_eq!(saved.model.model, "after");
                }
                if let Some(peer) = foreign.as_ref() {
                    let actual = final_value.as_ref().unwrap();
                    assert_eq!(actual.etag, peer.etag);
                    assert_eq!(actual.value, peer.value);
                } else if reject {
                    assert_eq!(
                        final_value.as_ref().map(|d| &d.value),
                        old.as_ref().map(|d| &d.value)
                    );
                } else {
                    let actual = final_value.as_ref().unwrap();
                    assert_eq!(actual.etag, owned.etag);
                    assert_eq!(actual.value, owned.value);
                }
                println!(
                    "OUT|model|old={existing}|reject={reject}|peer={rival}|present={}|{status}",
                    final_value.is_some()
                );
                server.shutdown().await;
            }
        }
    }

    // Use real profile publication and let its commit callback fail/succeed.
    // A mode in memory but no stored value simulates externally cleared metadata.
    let key = "behavior-selection.json";
    for existing in [false, true] {
        for reject in [false, true] {
            for rival in ["none", "different", "same"] {
                let root = tempfile::tempdir().unwrap();
                let path = root.path().join("profile.json");
                let mut config = crate::test_model::config();
                config.modes.insert(
                    "quiet".into(),
                    BehaviorModeDefinition {
                        permission_mode: Some(PermissionMode::Plan),
                        ..Default::default()
                    },
                );
                std::fs::write(&path, serde_json::to_vec(&config).unwrap()).unwrap();
                let server =
                    AgentAppServer::launch(config.clone(), root.path().into(), Some(&path))
                        .await
                        .unwrap();
                server.set_behavior_mode("quiet".into()).await.unwrap();
                assert_eq!(server.permission_mode().await, PermissionMode::Plan);
                let store = server.runtime.session_store().unwrap();
                let first = store.read_metadata_document(key).await.unwrap().unwrap();
                if !existing {
                    store
                        .compare_exchange_metadata(key.into(), Some(first.etag), None)
                        .await
                        .unwrap();
                }
                let old = store.read_metadata_document(key).await.unwrap();
                assert_eq!(old.is_some(), existing);
                let epoch = server.runtime.module_epoch().await;
                config.modes.remove("quiet");
                let assembly = crate::app_server::prepare_assembly(
                    config.clone().into(),
                    root.path(),
                    Some(&path),
                )
                .await
                .unwrap();
                let mut calls = 0;
                let mut expected = None;
                let result = server
                    .publish_profile(assembly, None, || async {
                        calls += 1;
                        let written = store.read_metadata_document(key).await?.unwrap();
                        assert_eq!(written.value["selection"]["selected"], json!(null));
                        match rival {
                            "different" => store.write_metadata(key, first.value.clone()).await?,
                            "same" => store.write_metadata(key, written.value.clone()).await?,
                            _ => {}
                        }
                        expected = store.read_metadata_document(key).await?;
                        assert_eq!(
                            expected.as_ref().unwrap().etag == written.etag,
                            rival == "none"
                        );
                        if reject {
                            return Err(
                                anyhow::anyhow!("source refused").context("profile publication")
                            );
                        }
                        Ok(())
                    })
                    .await;
                assert_eq!(calls, 1);
                assert_eq!(result.is_err(), reject);
                let status = result.err().map(|e| format!("{e:#}")).unwrap_or_default();
                let final_value = store.read_metadata_document(key).await.unwrap();
                if reject {
                    assert!(
                        status.ends_with("profile publication: source refused"),
                        "{status}"
                    );
                    assert_eq!(
                        status.contains("behavior selection rollback also failed:"),
                        rival != "none",
                        "{status}"
                    );
                    assert_eq!(server.runtime.module_epoch().await, epoch);
                    assert_eq!(server.permission_mode().await, PermissionMode::Plan);
                    assert_eq!(
                        server.behavior.read().await.selected.as_deref(),
                        Some("quiet")
                    );
                } else {
                    assert_ne!(server.runtime.module_epoch().await, epoch);
                    assert_eq!(server.permission_mode().await, config.permissions.mode);
                    assert_eq!(server.behavior.read().await.selected, None);
                }
                if reject && rival == "none" {
                    assert_eq!(
                        final_value.as_ref().map(|d| &d.value),
                        old.as_ref().map(|d| &d.value)
                    );
                } else {
                    let actual = final_value.as_ref().unwrap();
                    let want = expected.as_ref().unwrap();
                    assert_eq!(actual.etag, want.etag);
                    assert_eq!(actual.value, want.value);
                }
                println!(
                    "OUT|behavior|old={existing}|reject={reject}|peer={rival}|present={}|{status}",
                    final_value.is_some()
                );
                server.shutdown().await;
            }
        }
    }

    // The permission writer shares the mode metadata but owns its own profile write.
    use proteus_contracts::app_protocol::settings::SessionSettingUpdate;
    for existing in [false, true] {
        for reject in [false, true] {
            let root = tempfile::tempdir().unwrap();
            let cwd = tempfile::tempdir().unwrap();
            let server = launch(root.path(), cwd.path()).await;
            let store = server.runtime.session_store().unwrap();
            assert_eq!(server.permission_mode().await, PermissionMode::Normal);
            if existing {
                server
                    .set_permission_mode(PermissionMode::Plan)
                    .await
                    .unwrap();
                server
                    .set_permission_mode(PermissionMode::Normal)
                    .await
                    .unwrap();
            }
            let old = store.read_metadata_document(key).await.unwrap();
            assert_eq!(old.is_some(), existing);
            let last = profile_preference_path(
                &crate::test_model::config().profile.name,
                &root.path().join("config.toml"),
                "permission-selections",
                None,
            )
            .unwrap();
            if reject {
                std::fs::create_dir_all(&last).unwrap();
            }
            let result = server
                .set_session_setting(SessionSettingUpdate {
                    id: "mode".into(),
                    value: json!("plan"),
                })
                .await;
            assert_eq!(result.is_err(), reject);
            let actual = store.read_metadata_document(key).await.unwrap();
            let status = result
                .err()
                .map(|e| format!("{e:#}").replace(&last.display().to_string(), "<last>"))
                .unwrap_or_default();
            if reject {
                assert!(status.contains("persist selection <last>"), "{status}");
                assert_eq!(server.permission_mode().await, PermissionMode::Normal);
                assert_eq!(
                    actual.as_ref().map(|d| &d.value),
                    old.as_ref().map(|d| &d.value)
                );
                assert!(last.is_dir());
            } else {
                assert_eq!(server.permission_mode().await, PermissionMode::Plan);
                assert_eq!(
                    actual.as_ref().unwrap().value["selection"]["permission_override"],
                    json!(PermissionMode::Plan)
                );
                let saved: serde_json::Value =
                    serde_json::from_slice(&std::fs::read(&last).unwrap()).unwrap();
                assert_eq!(saved["mode"], json!(PermissionMode::Plan));
            }
            println!(
                "OUT|permission|old={existing}|reject={reject}|peer=none|present={}|{status}",
                actual.is_some()
            );
            server.shutdown().await;
        }
    }
}
