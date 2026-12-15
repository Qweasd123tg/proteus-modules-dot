
#[cfg(test)]
#[test]
fn arch171_typed_retry_survives_legitimate_conversation_handback() {
    use crate::tests::{Fixture, text};
    use base64::{Engine, engine::general_purpose::STANDARD};
    use proteus_contracts::{domain::ImageRef, model_standard::{CanonicalMessage, ContentPart, MessageRole}};
    use SessionStorageRequest::*;
    for kind in [BackendKind::Jsonl, BackendKind::Sqlite] {
        let mut f = Fixture::new(kind);
        f.append(vec![text("sealed donor")]);
        let source = f.descriptor.local_path.clone().unwrap();
        let id = f.descriptor.session.session_id;
        f.service.execute(ReleaseWriter { lease: f.lease.clone() }).unwrap();
        activate_conversation(&source, id).unwrap();
        let SessionStorageResponse::Session { descriptor } =
            f.service.execute(Open { path: source.clone() }).unwrap()
        else { panic!("missing canonical descriptor"); };
        let SessionStorageResponse::Writer { lease, revision } =
            f.service.execute(AcquireWriter { session: descriptor.session }).unwrap()
        else { panic!("missing canonical writer"); };
        assert_eq!(revision.session_seq, 1);
        f.lease = lease;
        let data = b"ordinary attachment";
        let blob = StorageBlobRef { sha256: crate::io::sha256_hex(data), bytes: data.len() as u64 };
        let SessionStorageResponse::Blob { local_path: Some(active_path), .. } =
            f.service.execute(PutBlob {
                lease: f.lease.clone(),
                operation_id: Uuid::new_v4(),
                data_base64: STANDARD.encode(data),
                expected: blob.clone(),
            }).unwrap()
        else { panic!("missing canonical media path"); };
        assert_eq!(active_path, source.join(".conversation").join("images").join(&blob.sha256));
        let message = CanonicalMessage::new(MessageRole::User, vec![ContentPart::Image {
            image: ImageRef { id: blob.sha256.clone(), path: active_path, name: "fixture.png".into(), mime_type: "image/png".into() },
        }]);
        let original = f.append(vec![message]);
        f.service.execute(ReleaseWriter { lease: f.lease.clone() }).unwrap();
        let rolled_back = crate::rollback_conversation(&source, id).unwrap();
        assert_eq!(rolled_back.session_seq, 2);
        let SessionStorageResponse::Session { descriptor } =
            f.service.execute(Open { path: source.clone() }).unwrap()
        else { panic!("missing handed-back descriptor"); };
        let SessionStorageResponse::Writer { lease, .. } =
            f.service.execute(AcquireWriter { session: descriptor.session.clone() }).unwrap()
        else { panic!("missing handed-back writer"); };
        let SessionStorageResponse::Committed { ack } =
            f.service.execute(Commit { commit: StorageCommit { lease: lease.clone(), ..original.clone() } }).unwrap()
        else { panic!("the original ACK was lost"); };
        assert_eq!(ack.operation_id, original.operation_id);
        assert_eq!(ack.revision, rolled_back);
        let JournalEntry::HistoryMutated(item) = &ack.record.entry else { panic!("wrong journal entry"); };
        let image = item.messages.iter().flat_map(CanonicalMessage::image_refs).next().unwrap();
        let legacy_path = source.join("images").join(&blob.sha256);
        assert_eq!(image.path, legacy_path);
        assert_eq!(std::fs::read(&legacy_path).unwrap(), data);
        let SessionStorageResponse::Resumed { state } = f.service.execute(Resume { lease: lease.clone() }).unwrap()
        else { panic!("missing legacy resume"); };
        assert_eq!(state.conversation.revision, rolled_back);
        assert_eq!(state.conversation.messages.len(), 2);
        f.service.execute(ReleaseWriter { lease }).unwrap();
        println!("handback-case|{kind:?}|verified");
    }
}
