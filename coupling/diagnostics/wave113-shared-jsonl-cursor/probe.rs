
#[cfg(test)]
mod w113_oracle {
    use super::*;
    use crate::tests::text;
    use proteus_contracts::storage::journal::{HistoryMutated, HistoryMutationKind};
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };
    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static ACTIVE: AtomicBool = AtomicBool::new(false);
    static ALLOC64: AtomicUsize = AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if layout.size()==64 && ACTIVE.load(Relaxed) {
                ALLOC64.fetch_add(1, Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    #[test]
    fn shared_blocks_cold_hit_and_spill_keep_canonical_messages() {
        use uuid::Uuid;
        for count in [16,257,1152,16*258+3] {
            let dir=tempfile::tempdir().unwrap();
            let messages=(0..count).map(|index| {
                let mut message=text(&format!("shared message {index}:{}", "x".repeat(48)));
                message.id=Uuid::from_u128(16+index);
                message.parts[0].part_id=Uuid::from_u128(9999+index);
                message
            }).collect::<Vec<_>>();
            let expected=JournalRecord {
                schema_version:JOURNAL_SCHEMA_VERSION,
                record_id:Uuid::from_u128(1),
                session_seq:1,
                timestamp_ms:0,
                session_id:Uuid::from_u128(2),
                execution_id: None,
                thread_id: Some(Uuid::from_u128(3)),
                turn_id:None,
                entry:JournalEntry::HistoryMutated(HistoryMutated{
                    previous_revision:0,new_revision:1,mutation:HistoryMutationKind::Append,messages,
                    compaction:None,tool_results:vec![],
                }),
            };
            let (line,files)=encode(dir.path(),&expected,DEFAULT_BLOB_THRESHOLD).unwrap();
            let serialized=serde_json::to_vec(&expected).unwrap();
            let mut cache=ReplayReadCache::default();
            for i in [0,1] {
                ALLOC64.store(0,Relaxed);
                ACTIVE.store(true,Relaxed);
                let decoded=decode_replaying(dir.path(),expected.session_id,&line,&mut cache);
                ACTIVE.store(false,Relaxed);
                let calls=ALLOC64.load(Relaxed);
                let (actual,external)=decoded.unwrap();
                assert!(external);
                let actual=actual.into_record();
                assert_eq!(actual,expected);
                let bytes=serde_json::to_vec(&actual).unwrap();
                assert_eq!(bytes,serialized);
                println!("messages={count} pass={i} alloc64={calls} wire={}",crate::io::sha256_hex(&bytes));
            }
            let corrupt=dir.path().join("blobs").join(files.iter().find(|name| name.starts_with("shared")).unwrap());
            let mut bytes=std::fs::read(&corrupt).unwrap();
            bytes[0]^=1;
            std::fs::write(corrupt,bytes).unwrap();
            let error=match decode_replaying(dir.path(),expected.session_id,&line,&mut cache) {
                Ok(_) => panic!("changed block accepted"),
                Err(error)=>error,
            };
            assert_eq!(error.to_string(),"shared journal message node hash mismatch");
        }
    }
}
