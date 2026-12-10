
mod w109_oracle {
    use super::*;
    use base64::{Engine, engine::general_purpose::STANDARD};
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static ACTIVE: AtomicBool = AtomicBool::new(false);
    static ALLOC: AtomicUsize = AtomicUsize::new(0);
    static REALLOC: AtomicUsize = AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if ACTIVE.load(Relaxed) {
                ALLOC.fetch_add(1, Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            if ACTIVE.load(Relaxed) {
                REALLOC.fetch_add(1, Relaxed);
            }
            unsafe { System.realloc(ptr, layout, size) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    #[test]
    fn attachment_reads_keep_wire_data_limits_and_hash_checks() {
        for kind in backends() {
            let fixture = Fixture::new(kind);
            for size in [31, 4096, 32*1024, 128*1024, 256*1024, 256*1024+1] {
                let bytes=(0..size).map(|i: usize| i.wrapping_mul(17).wrapping_add(i>>6) as u8).collect::<Vec<_>>();
                let stored=StorageBlobRef {sha256:crate::io::sha256_hex(&bytes),bytes:size as u64};
                let data_base64=STANDARD.encode(&bytes);
                let put=fixture.service.execute(SessionStorageRequest::PutBlob {
                    lease:fixture.lease.clone(), operation_id:uuid::Uuid::new_v4(),
                    data_base64:data_base64.clone(), expected:stored.clone(),
                }).unwrap();
                let SessionStorageResponse::Blob{local_path:Some(path),..}=put else {panic!("no local attachment")};
                let expected=SessionStorageResponse::BlobData{blob:stored.clone(),data_base64};
                let session=&fixture.descriptor.session;
                let by_ref=SessionStorageRequest::ReadBlob{session:session.clone(),blob:stored.clone()};
                let by_hash=SessionStorageRequest::ReadBlobByHash{session:session.clone(),sha256:stored.sha256.clone(),max_bytes:stored.bytes};
                for (label, request) in [("ref",by_ref.clone()),("hash",by_hash.clone())] {
                    let req=request.clone();
                    ALLOC.store(0,Relaxed);
                    REALLOC.store(0,Relaxed);
                    ACTIVE.store(true,Relaxed);
                    let actual=fixture.service.execute(req);
                    ACTIVE.store(false,Relaxed);
                    let actual=actual.unwrap();
                    request.validate_response(&actual).unwrap();
                    assert_eq!(actual,expected);
                    let wire=serde_json::to_vec(&actual).unwrap();
                    assert_eq!(wire,serde_json::to_vec(&expected).unwrap());
                    println!("{kind:?}/{size}/{label}: alloc={} realloc={} wire={}",ALLOC.load(Relaxed),REALLOC.load(Relaxed),crate::io::sha256_hex(&wire));
                }
                let lower=SessionStorageRequest::ReadBlobByHash{session:session.clone(),sha256:stored.sha256.clone(),max_bytes:stored.bytes-1};
                assert_eq!(fixture.service.execute(lower).unwrap_err().to_string(),format!("storage object exceeds {} bytes",stored.bytes-1));
                let wrong=SessionStorageRequest::ReadBlob{session:session.clone(),blob:StorageBlobRef{sha256:stored.sha256.clone(),bytes:stored.bytes-1}};
                assert_eq!(fixture.service.execute(wrong).unwrap_err().to_string(),"blob size/hash mismatch");
                assert_eq!(std::fs::read(&path).unwrap(),bytes);
                let mut tampered=bytes.clone();
                tampered[0]^=128;
                std::fs::write(&path,&tampered).unwrap();
                assert_eq!(fixture.service.execute(by_hash).unwrap_err().to_string(),"blob hash mismatch");
                assert_eq!(fixture.service.execute(by_ref).unwrap_err().to_string(),"blob size/hash mismatch");
                assert_eq!(std::fs::read(path).unwrap(),tampered);
            }
        }
    }
}
