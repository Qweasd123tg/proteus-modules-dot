
#[cfg(test)]
mod lifetime_probe {
    use super::*;
    use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell};
    use uuid::Uuid;

    thread_local! {
        static TRACK: Cell<Option<(isize, isize)>> = const { Cell::new(None) };
    }

    fn add(change: isize) {
        let _ = TRACK.try_with(|track| {
            if let Some((current, peak)) = track.get() {
                let current = current + change;
                track.set(Some((current, peak.max(current))));
            }
        });
    }

    struct CountRequestedBytes;
    #[global_allocator]
    static ALLOC: CountRequestedBytes = CountRequestedBytes;

    // SAFETY: allocation semantics are exactly System's. Tracking only touches
    // a non-allocating thread-local Cell; only the fixture thread is enabled.
    unsafe impl GlobalAlloc for CountRequestedBytes {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            let ptr = unsafe { System.alloc(layout) };
            if !ptr.is_null() { add(layout.size() as isize); }
            ptr
        }

        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) };
            add(-(layout.size() as isize));
        }

        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            let ptr = unsafe { System.realloc(ptr, layout, size) };
            if !ptr.is_null() { add(size as isize - layout.size() as isize); }
            ptr
        }
    }

    #[test]
    fn allocated_payload_lifetimes_and_exact_persisted_bytes() {
        for (name, size) in [("inline", 190 * 1024), ("external", 6 * 1024 * 1024)] {
            let dir = tempfile::tempdir().unwrap();
            let mut message = crate::tests::text(&"x".repeat(size));
            message.id = Uuid::from_u128(2);
            message.parts[0].part_id = Uuid::from_u128(3);
            message.metadata = serde_json::json!({"extras":["é\n\"", 1e-200, -0.0]});
            let record = JournalRecord {
                schema_version: JOURNAL_SCHEMA_VERSION,
                record_id: Uuid::from_u128(4),
                session_seq: 1,
                timestamp_ms: 1234,
                session_id: Uuid::from_u128(5),
                execution_id: None,
                thread_id: Some(Uuid::from_u128(6)),
                turn_id: None,
                entry: JournalEntry::HistoryMutated(HistoryMutated {
                    previous_revision: 0,
                    new_revision: 1,
                    mutation: HistoryMutationKind::Append,
                    messages: vec![message],
                    compaction: None,
                    tool_results: vec![],
                }),
            };
            TRACK.with(|track| track.set(Some((0, 0))));
            let written = encode(dir.path(), &record, DEFAULT_BLOB_THRESHOLD);
            let peak = TRACK.with(|track| track.replace(None).unwrap().1);
            let (line, files) = written.unwrap();
            assert_eq!(decode(dir.path(), record.session_id, &line).unwrap(), (record, name=="external"));
            let wire = crate::io::sha256_hex(&line);
            let file_hashes: Vec<_> = files.iter().map(|file| {
                let file = dir.path().join("blobs").join(file);
                crate::io::sha256_hex(&std::fs::read(file).unwrap())
            }).collect();
            println!("LIFETIME {name} {peak} {wire} {}", serde_json::to_string(&file_hashes).unwrap());
        }
    }
}
