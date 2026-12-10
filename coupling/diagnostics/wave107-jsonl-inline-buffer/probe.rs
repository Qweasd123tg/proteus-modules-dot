
#[cfg(test)]
mod w107_oracle {
    use super::*;
    use crate::tests::text;
    use proteus_contracts::{
        domain::{new_record_id, new_session_id, new_thread_id},
        storage::journal::{HistoryMutated, HistoryMutationKind},
    };
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static COUNTING: AtomicBool = AtomicBool::new(false);
    static ALLOC: AtomicUsize = AtomicUsize::new(0);
    static REALLOC: AtomicUsize = AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if COUNTING.load(Relaxed) {
                ALLOC.fetch_add(1, Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            if COUNTING.load(Relaxed) {
                REALLOC.fetch_add(1, Relaxed);
            }
            unsafe { System.realloc(ptr, layout, size) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    fn fixture(count: usize, size: usize) -> JournalRecord {
        let prefix = "quoted\" slash\\ eol\n русский 🦀";
        JournalRecord {
            schema_version: JOURNAL_SCHEMA_VERSION,
            record_id: new_record_id(),
            session_seq: 1,
            timestamp_ms: 1234,
            session_id: new_session_id(),
            execution_id: None,
            thread_id: Some(new_thread_id()),
            turn_id: None,
            entry: JournalEntry::HistoryMutated(HistoryMutated {
                previous_revision: 0,
                new_revision: 1,
                mutation: HistoryMutationKind::Append,
                messages: (0..count).map(|n| text(&format!("{prefix}{n}{}", "x".repeat(size)))).collect(),
                compaction: None,
                tool_results: vec![],
            }),
        }
    }

    #[test]
    fn jsonl_reuses_measurement_buffer_without_changing_any_persisted_bytes() {
        let root = PathBuf::from(std::env::var_os("W107_ROOT").unwrap());
        let fixture_root = root.join("fixtures");
        let phase = std::env::var("W107_PHASE").unwrap();
        std::fs::create_dir_all(&fixture_root).unwrap();
        for (label, count, size) in [
            ("inline-tiny", 1, 0),
            ("inline-1k", 1, 1024),
            ("inline-32k", 1, 32*1024),
            ("inline-180k", 1, 180*1024),
            ("threshold-plus-one", 1, 32*1024),
            ("threshold-equality", 1, 32*1024),
            ("blob", 1, 320*1024),
            ("shared-block", 19, 512),
        ] {
            let path = fixture_root.join(format!("{label}.json"));
            let row = if phase == "A" {
                let row = fixture(count, size);
                std::fs::write(&path, serde_json::to_vec(&row).unwrap()).unwrap();
                row
            } else {
                serde_json::from_slice::<JournalRecord>(&std::fs::read(&path).unwrap()).unwrap()
            };
            let dir = root.join(&phase).join(label);
            std::fs::create_dir_all(&dir).unwrap();
            let plain_bytes = compact_json_len(&row.entry.stored_payload_value().unwrap()).unwrap();
            let threshold = match label {
                "threshold-plus-one" => plain_bytes + 1,
                "threshold-equality" => plain_bytes,
                _ => DEFAULT_BLOB_THRESHOLD,
            };
            for pass in 0..2 {
                let mut verified = VerifiedNodes::default();
                ALLOC.store(0, Relaxed);
                REALLOC.store(0, Relaxed);
                COUNTING.store(true, Relaxed);
                let (line, files) = encode_cached(&dir, &row, threshold, &mut verified).unwrap();
                COUNTING.store(false, Relaxed);
                let alloc = ALLOC.load(Relaxed);
                let realloc = REALLOC.load(Relaxed);
                assert_eq!(line.last(), Some(&b'\n'));
                assert_eq!(decode(&dir, row.session_id, &line).unwrap().0, row);
                std::fs::write(dir.join(format!("line.{pass}.jsonl")), &line).unwrap();
                std::fs::write(dir.join(format!("paths.{pass}.json")), serde_json::to_vec(&files).unwrap()).unwrap();
                println!("{label} pass={pass} alloc={alloc} realloc={realloc} line_len={} line_cap={}",line.len(),line.capacity());
            }
        }
    }
}
