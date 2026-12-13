// Append in a disposable Core checkout to process_adapters/session_storage/tests.rs.
#[tokio::test]
async fn storage_worker_graph_witness_uses_real_broker() {
    use crate::contracts::*;
    use crate::domain::{new_record_id, new_session_id, new_thread_id};
    use crate::model_standard::{CanonicalMessage, MessageRole};
    use proteus_contracts::storage::journal::*;

    let worker = std::env::var("PROTEUS_TEST_SESSION_STORAGE_MODULE").unwrap();
    for backend in ["jsonl", "sqlite"] {
        let root = tempfile::tempdir().unwrap();
        let workspace = tempfile::tempdir().unwrap();
        let config = serde_json::from_value(json!({
            "modules":{"session_storage":backend},
            "components":{"storage":{"command":worker,"exports":{"session_storage":{(backend):{}}}}}
        }))
        .unwrap();
        let storage = ModuleCatalog::selected_session_storage(&config, workspace.path())
            .unwrap()
            .unwrap();
        assert!(storage.supports_display_projection());
        let SessionStorageResponse::Session { descriptor } = storage
            .execute(SessionStorageRequest::Create {
                config_root: root.path().into(),
                workspace_path: workspace.path().into(),
                session_id: new_session_id(),
                parent_session_id: None,
            })
            .await
            .unwrap()
        else {
            panic!("session")
        };
        let SessionStorageResponse::Writer { lease, revision } = storage
            .execute(SessionStorageRequest::AcquireWriter {
                session: descriptor.session.clone(),
            })
            .await
            .unwrap()
        else {
            panic!("writer")
        };
        let message = CanonicalMessage::text(MessageRole::User, "synthetic record ☕");
        let commit = StorageCommit {
            lease,
            operation_id: new_record_id(),
            expected: revision,
            timestamp_ms: 42,
            attribution: StorageRecordAttribution {
                execution_id: None,
                thread_id: Some(new_thread_id()),
                turn_id: None,
            },
            entry: JournalEntry::HistoryMutated(HistoryMutated {
                previous_revision: 0,
                new_revision: 1,
                mutation: HistoryMutationKind::Append,
                messages: vec![message.clone()],
                compaction: None,
                tool_results: vec![],
            }),
        };
        let SessionStorageResponse::Committed { ack } = storage
            .execute(SessionStorageRequest::Commit { commit })
            .await
            .unwrap()
        else {
            panic!("commit")
        };
        let SessionStorageResponse::Snapshot { snapshot } = storage
            .execute(SessionStorageRequest::OpenSnapshot {
                session: descriptor.session.clone(),
            })
            .await
            .unwrap()
        else {
            panic!("snapshot")
        };
        let SessionStorageResponse::Conversation { conversation } = storage
            .execute(SessionStorageRequest::ReadConversation {
                snapshot,
                point: StorageHistoryPoint::Current,
            })
            .await
            .unwrap()
        else {
            panic!("conversation")
        };
        assert_eq!(conversation.messages, [message.clone()]);

        let SessionStorageResponse::DisplaySnapshot {
            projection: Some(projection),
        } = storage
            .execute(SessionStorageRequest::OpenDisplaySnapshot {
                session: descriptor.session.clone(),
            })
            .await
            .unwrap()
        else {
            panic!("display projection")
        };
        let page = storage
            .execute(SessionStorageRequest::ReadDisplayRecords {
                snapshot: projection.snapshot.clone(),
                after_seq: 0,
                limit: 2,
            })
            .await
            .unwrap();
        let row = serde_json::to_string(&page).unwrap();
        assert!(row.contains("synthetic record ☕"), "{row}");
        storage
            .execute(SessionStorageRequest::ReleaseSnapshot {
                snapshot: projection.snapshot.clone(),
            })
            .await
            .unwrap();
        let result = storage
            .execute(SessionStorageRequest::ReadDisplayRecords {
                snapshot: projection.snapshot,
                after_seq: 0,
                limit: 2,
            })
            .await;
        assert!(result.is_err(), "released snapshot must be rejected");
        println!(
            "storage-host-proof {}",
            json!({
                "backend":backend, "revision":ack.revision, "display_text_present":true, "released_snapshot_rejected":true,
            })
        );
    }
}
