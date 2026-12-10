
mod w108_oracle {
    use super::*;
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    const SIZE: usize = 16_384;
    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static ACTIVE: AtomicBool = AtomicBool::new(false);
    static COUNT: AtomicUsize = AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if layout.size() == SIZE && ACTIVE.load(Relaxed) {
                COUNT.fetch_add(1, Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    #[test]
    fn historical_prefix_fold_adopts_owned_rows_without_changing_compare_response() {
        for (kind, label) in [
            (BackendKind::Jsonl, "jsonl"),
            (BackendKind::Sqlite, "sqlite-stock"),
            (BackendKind::Sqlite, "sqlite-legacy"),
        ] {
            let mut fixture = Fixture::new(kind);
            for i in 0..8 {
                fixture.append_owned(vec![text(&format!("{i}{}", "x".repeat(SIZE-1)))]);
            }
            let prefix = fixture.snapshot();
            for i in 0..4 {
                fixture.append_owned(vec![text(&format!("suffix {i}"))]);
            }
            if label=="sqlite-legacy" {
                let conn=rusqlite::Connection::open(fixture.descriptor.record_location.as_ref().unwrap()).unwrap();
                conn.execute_batch("BEGIN;
                 ALTER TABLE journal RENAME TO legacy;
                 CREATE TABLE journal(sequence INTEGER PRIMARY KEY, record_id TEXT UNIQUE NOT NULL, payload BLOB NOT NULL);
                 INSERT INTO journal SELECT * FROM legacy;
                 DROP TABLE legacy;
                 COMMIT;").unwrap();
            }
            let journal=fixture.descriptor.record_location.as_ref().unwrap();
            let before=std::fs::read(journal).unwrap();
            let cold=StorageService::new(kind);
            let SessionStorageResponse::Snapshot { snapshot } = cold.execute(SessionStorageRequest::OpenSnapshot {
                session:fixture.descriptor.session.clone()
            }).unwrap() else { panic!("missing ready snapshot") };
            for (scenario, matched) in [("bad-hash",false),("wrong-history-rev",false),("match",true),("match-cached",true)] {
                let mut at=prefix.clone();
                if scenario=="bad-hash" { at.content_sha256="0".repeat(64); }
                if scenario=="wrong-history-rev" { at.revision.history_revision-=1; }
                let request=SessionStorageRequest::CompareSnapshots { snapshot: snapshot.clone(), prefix: at };
                crate::diagnostics::reset();
                COUNT.store(0,Relaxed);
                ACTIVE.store(true,Relaxed);
                let actual=cold.execute(request).unwrap();
                ACTIVE.store(false,Relaxed);
                let exact_alloc=COUNT.load(Relaxed);
                let decoded=crate::diagnostics::get().decoded;
                assert_eq!(actual, SessionStorageResponse::SnapshotPrefix { matches: matched });
                assert_eq!(decoded, match (kind, scenario) {
                    (BackendKind::Jsonl, "bad-hash") => 12,
                    (BackendKind::Jsonl, "match" | "wrong-history-rev") => 24,
                    (BackendKind::Sqlite, "match" | "wrong-history-rev") => 12,
                    (_, _) => 0,
                });
                println!("{label}/{scenario}: alloc16KiB={exact_alloc}, decoded={decoded}, response={}",serde_json::to_string(&actual).unwrap());
            }
            assert_eq!(std::fs::read(journal).unwrap(), before);
        }
    }
}
