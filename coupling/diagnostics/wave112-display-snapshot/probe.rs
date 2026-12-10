
mod w112_oracle {
    use super::*;
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static ACTIVE: AtomicBool = AtomicBool::new(false);
    static ALLOC: AtomicUsize = AtomicUsize::new(0);
    static BYTES: AtomicUsize = AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if ACTIVE.load(Relaxed) {
                ALLOC.fetch_add(1, Relaxed);
                BYTES.fetch_add(layout.size(), Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    #[test]
    fn display_open_shares_blob_inventory_with_the_suspended_writer() {
        for blob_count in [0,128,512] {
            let mut f=Fixture::new(BackendKind::Jsonl);
            let messages = (0..2).map(|index| {
                let mut message=text(&format!("session witness {index}"));
                message.id=uuid::Uuid::from_u128(16+index);
                message.parts[0].part_id=uuid::Uuid::from_u128(32+index);
                message
            }).collect::<Vec<_>>();
            f.append_owned(messages.clone());
            f.service.execute(SessionStorageRequest::ReleaseWriter{lease:f.lease.clone()}).unwrap();
            let dir=f.descriptor.local_path.as_deref().unwrap();
            let path=f.descriptor.record_location.as_deref().unwrap();
            let raw=std::fs::read(path).unwrap();
            let blobs=dir.join("blobs").join("history-witness");
            if blob_count!=0 {
                std::fs::create_dir_all(&blobs).unwrap();
                for index in 0..blob_count {
                    std::fs::write(blobs.join(format!("{index:064x}.bin")),b"synthetic prior entry").unwrap();
                }
            }
            let req=SessionStorageRequest::OpenDisplaySnapshot{session:f.descriptor.session.clone()};
            ALLOC.store(0,Relaxed);
            BYTES.store(0,Relaxed);
            ACTIVE.store(true,Relaxed);
            let response=f.service.execute(req);
            ACTIVE.store(false,Relaxed);
            let allocations=ALLOC.load(Relaxed);
            let logical_bytes=BYTES.load(Relaxed);
            let SessionStorageResponse::DisplaySnapshot{projection:Some(projection)}=response.unwrap() else {panic!("no display projection")};
            assert_eq!(projection.state.conversation.messages,messages);
            let SessionStorageResponse::Records{page}=f.service.execute(SessionStorageRequest::ReadDisplayRecords {
                snapshot:projection.snapshot.clone(), after_seq:0, limit:10,
            }).unwrap() else {panic!("no display records")};
            assert_eq!(page.records.len(),1);
            let JournalEntry::HistoryMutated(mutation)=&page.records[0].entry else {panic!("expected history mutation")};
            assert_eq!(mutation.messages,messages);
            assert_eq!(std::fs::read(path).unwrap(),raw);
            assert!(dir.join(".storage-catalog-v1.json").is_file());

            crate::diagnostics::reset();
            let SessionStorageResponse::Writer{lease,..}=f.service.execute(SessionStorageRequest::AcquireWriter{session:f.descriptor.session.clone()}).unwrap() else {panic!("no writer")};
            let resumed=f.service.execute(SessionStorageRequest::Resume{lease}).unwrap();
            assert_eq!(resumed,SessionStorageResponse::Resumed{state:projection.state.clone()});
            assert_eq!(crate::diagnostics::get().decoded,0);
            let digest=crate::io::sha256_hex(&serde_json::to_vec(&projection.state.conversation).unwrap());
            println!("blobs={blob_count} alloc={allocations} requested_bytes={logical_bytes} decode_on_resume=0 output={digest}");
        }
    }
}
