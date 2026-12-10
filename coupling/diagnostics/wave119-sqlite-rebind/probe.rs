
#[cfg(test)]
mod wave119_close_witness {
    use super::*;
    use crate::tests::{Fixture, text};
    use rusqlite::{Connection, OpenFlags};
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    struct Alloc;
    #[global_allocator]
    static GLOBAL: Alloc = Alloc;
    static ACTIVE: AtomicBool = AtomicBool::new(false);
    static COUNT: AtomicUsize = AtomicUsize::new(0);
    static BYTES: AtomicUsize = AtomicUsize::new(0);
    unsafe impl GlobalAlloc for Alloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if ACTIVE.load(Relaxed) {
                COUNT.fetch_add(1, Relaxed);
                BYTES.fetch_add(layout.size(), Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            if ACTIVE.load(Relaxed) {
                COUNT.fetch_add(1, Relaxed);
                BYTES.fetch_add(size, Relaxed);
            }
            unsafe { System.realloc(p, layout, size) }
        }
        unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
            unsafe { System.dealloc(p, layout) }
        }
    }
    fn measured<T>(f: impl FnOnce() -> T) -> (T, usize, usize) {
        COUNT.store(0, Relaxed);
        BYTES.store(0, Relaxed);
        ACTIVE.store(true, Relaxed);
        let result = f();
        ACTIVE.store(false, Relaxed);
        (result, COUNT.load(Relaxed), BYTES.load(Relaxed))
    }

    fn rows(db: &Path) -> Vec<Vec<u8>> {
        let conn = Connection::open_with_flags(db, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        conn.prepare("SELECT payload FROM journal ORDER BY sequence").unwrap()
            .query_map([], |r| r.get(0)).unwrap()
            .collect::<std::result::Result<_,_>>().unwrap()
    }

    #[test]
    fn writer_close_persists_only_changed_head() {
        let mut oracle = Vec::new();
        for count in [1, 12, 48] {
            for pinned_reader in [false, true] {
                let mut f = Fixture::new(BackendKind::Sqlite);
                let input = (0..count)
                    .map(|i| text(&format!("строка {i} 🦀")))
                    .collect::<Vec<_>>();
                for message in &input {
                    f.append(vec![message.clone()]);
                }
                let journal = f.descriptor.record_location.as_ref().unwrap();
                let mut wal = journal.clone().into_os_string();
                wal.push("-wal");
                let wal = PathBuf::from(wal);
                let dir = f.descriptor.local_path.as_ref().unwrap();
                let index = dir.join(".storage-catalog-v1.json");
                let expected = f.service.catalog_summary(dir, false, &|| false).unwrap();
                let read = pinned_reader.then(|| {
                    let SessionStorageResponse::Snapshot { snapshot } = f.service.execute(
                        SessionStorageRequest::OpenSnapshot { session: f.descriptor.session.clone() },
                    ).unwrap() else { panic!("expected pinned snapshot") };
                    snapshot
                });
                let expected_records = rows(journal);
                assert_eq!(expected_records.len(), count);
                assert!(std::fs::metadata(&wal).unwrap().len() > 0);
                let before = std::fs::read(&index).unwrap();
                let before_stamp = catalog::source_stamp(dir, BackendKind::Sqlite).unwrap();
                {
                    let state = f.service.lock_state().unwrap();
                    assert!(state.catalog_before_sqlite_close(&f.descriptor.session).is_some());
                }
                let (reply, allocations, bytes) =
                    measured(|| f.service.execute(SessionStorageRequest::ReleaseWriter { lease: f.lease }));
                assert!(matches!(reply.unwrap(), SessionStorageResponse::Done));
                let after_stamp = catalog::source_stamp(dir, BackendKind::Sqlite).unwrap();
                let after = std::fs::read(&index).unwrap();
                if pinned_reader {
                    assert!(wal.exists());
                    assert!(before_stamp == after_stamp);
                    assert_eq!(before, after, "no rewrite while WAL is pinned");
                } else {
                    assert!(!wal.exists(), "last connection should checkpoint and remove WAL");
                    assert!(before_stamp != after_stamp);
                    assert_ne!(before, after, "must rewrite index for the new physical stamps");
                }
                let before: serde_json::Value = serde_json::from_slice(&before).unwrap();
                let after: serde_json::Value = serde_json::from_slice(&after).unwrap();
                for key in ["revision", "fingerprint", "extent", "summary", "blobs"] {
                    assert_eq!(before["data"].get(key), after["data"].get(key), "{key}");
                }
                assert_eq!(rows(journal), expected_records);
                let external = StorageService::new(BackendKind::Sqlite);
                crate::diagnostics::reset();
                let summary = external.catalog_summary(dir, false, &|| false).unwrap();
                // File mtimes of the DB/WAL can change, but list facts and identity cannot.
                assert_eq!(summary.descriptor.session, expected.descriptor.session);
                assert_eq!(summary.message_count, count);
                assert_eq!(summary.preview, expected.preview);
                assert_eq!(crate::diagnostics::get().decoded, 0);
                let SessionStorageResponse::Snapshot { snapshot } = external.execute(
                    SessionStorageRequest::OpenSnapshot { session: f.descriptor.session.clone() },
                ).unwrap() else { panic!() };
                let SessionStorageResponse::Conversation { conversation } = external.execute(
                    SessionStorageRequest::ReadConversation { snapshot, point: proteus_contracts::contracts::session_storage::StorageHistoryPoint::Current },
                ).unwrap() else { panic!() };
                assert_eq!(conversation.messages, input);
                drop(external);
                if let Some(snapshot) = read {
                    assert!(matches!(f.service.execute(SessionStorageRequest::ReleaseSnapshot { snapshot }).unwrap(), SessionStorageResponse::Done));
                }
                let json = serde_json::json!({
                    "count":count, "pinned":pinned_reader, "rewrite":!pinned_reader,
                    "preview":summary.preview, "revision":conversation.revision,
                    "messages":conversation.messages.iter().map(|m|m.display_text()).collect::<Vec<_>>()
                });
                oracle.push(json);
                println!("rows={count} pinned={pinned_reader} rewrite={} alloc+realloc={allocations} bytes={bytes} disk-decode=0", !pinned_reader);
            }
        }
        std::fs::write(std::env::var_os("W119_ORACLE_FILE").unwrap(), serde_json::to_vec(&oracle).unwrap()).unwrap();
    }
}
