
#[cfg(test)]
#[test]
fn arch170_cursor_advances_only_after_validating_stage_and_tail_rows() {
    use crate::tests::{Fixture, text};
    use SessionStorageRequest::*;
    for kind in [BackendKind::Jsonl, BackendKind::Sqlite] {
        let mut f = Fixture::new(kind);
        let id = f.descriptor.session.session_id;
        for n in 1..=3 {
            f.append(vec![text(&format!("sealed row {n}"))]);
        }
        let path = f.descriptor.local_path.clone().unwrap();
        f.service.execute(ReleaseWriter { lease: f.lease.clone() }).unwrap();
        activate_conversation(&path, id).unwrap();
        let SessionStorageResponse::Session { descriptor } =
            f.service.execute(Open { path: path.clone() }).unwrap()
        else { panic!("missing reopened storage"); };
        let SessionStorageResponse::Writer { lease, revision } = f.service.execute(AcquireWriter {
            session: descriptor.session.clone(),
        }).unwrap() else { panic!("missing reopened writer"); };
        f.lease = lease;
        assert_eq!(revision.session_seq, 3);
        for n in 4..=6 {
            f.append(vec![text(&format!("live row {n}"))]);
        }
        f.service.execute(ReleaseWriter { lease: f.lease.clone() }).unwrap();
        let owner = owner(&path).unwrap().unwrap();
        let (prefix, tail, hash, fold) = replay_pinned(&owner, id, &|| false, |fold, row, _| {
            fold.apply_validated_owned(id, row)
        }).unwrap();
        let mut pinned = ConversationSnapshot::new(prefix, tail, id, hash);
        assert_eq!(fold.revision().session_seq, 6);
        assert_eq!(pinned.prefix.rows, 3);
        let digest = |p: &ConversationSnapshot| crate::io::digest_hex(p.page_cursor().hash.finish());
        let known_head = pinned.fingerprint().to_owned();
        for round in 0..=1 {
            for seq in 1..=pinned.extent() {
                let before = pinned.page_cursor().position;
                let old_hash = digest(&pinned);
                pinned.id = proteus_contracts::domain::new_session_id();
                let error = pinned.next().unwrap_err().to_string();
                assert_eq!(error, "Conversation journal row identity mismatch");
                assert_eq!(pinned.page_cursor().position, before);
                assert_eq!(digest(&pinned), old_hash);
                pinned.id = id;
                let actual = pinned.next().unwrap().unwrap();
                assert_eq!(actual.session_seq, seq);
                assert_eq!(pinned.page_cursor().position, seq);
                assert_eq!(Some(digest(&pinned)), pinned.prefix_fingerprint(seq).unwrap());
                println!("cursor-case|{kind:?}|{round}|{seq}|{}", if seq<=3 {"stage"} else {"tail"});
            }
            assert!(pinned.next().unwrap().is_none());
            assert_eq!(digest(&pinned), known_head);
            pinned.reset().unwrap();
            assert_eq!(pinned.page_cursor().position, 0);
        }
    }
}
