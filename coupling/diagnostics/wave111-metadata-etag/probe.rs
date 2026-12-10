
#[cfg(test)]
mod w111_oracle {
    use super::*;
    use crate::tests::{Fixture, backends};
    use proteus_contracts::contracts::{SessionStorageRequest, SessionStorageResponse};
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
    fn measured<T>(f: impl FnOnce()->T) -> (T,usize) {
        ALLOC64.store(0,Relaxed); ACTIVE.store(true,Relaxed);
        let value=f();
        ACTIVE.store(false,Relaxed);
        (value, ALLOC64.load(Relaxed))
    }

    #[test]
    fn current_etag_owner_keeps_metadata_reply_and_receipt_bytes() {
        for kind in backends() {
            let fixture=Fixture::new(kind);
            let dir=fixture.descriptor.local_path.as_deref().unwrap();
            let session=&fixture.descriptor.session;
            let read_req=|key: &str| SessionStorageRequest::ReadMetadata {session:session.clone(),key:key.into()};
            let cas_req=|id, key:&str, expected_etag, value| SessionStorageRequest::CompareExchangeMetadata {
               lease:fixture.lease.clone(), operation_id:Uuid::from_u128(id), key:key.into(), expected_etag, value
            };
            let val=serde_json::json!({"colour":"весенний \"океан\"", "enabled":true});
            let create=cas_req(1,"theme",None,Some(val.clone()));
            let expected=fixture.service.execute(create.clone()).unwrap();
            let before=std::fs::read(dir.join(FILE)).unwrap();
            let obj=metadata_object_path(dir,&crate::io::sha256_hex(&serde_json::to_vec(&val).unwrap()));
            let blob=std::fs::read(&obj).unwrap();
            for (case, request) in [("read",read_req("theme")),("receipt",create)] {
                let (out, count)=measured(||fixture.service.execute(request));
                let out=out.unwrap();
                assert_eq!(out,expected);
                assert_eq!(std::fs::read(dir.join(FILE)).unwrap(),before);
                assert_eq!(std::fs::read(&obj).unwrap(),blob);
                println!("{kind:?}/{case}: alloc64={count} wire={}",crate::io::sha256_hex(&serde_json::to_vec(&out).unwrap()));
            }
            std::fs::write(&obj,b"{}").unwrap();
            assert_eq!(fixture.service.execute(read_req("theme")).unwrap_err().to_string(),"metadata object hash mismatch");
            std::fs::write(&obj,blob).unwrap();

            let legacy_path=dir.join("old.json");
            let legacy=b"{\"show\":true}\n";
            std::fs::write(&legacy_path,legacy).unwrap();
            let initial=fixture.service.execute(read_req("old.json")).unwrap();
            assert_eq!(initial,SessionStorageResponse::Metadata {document:Some(StorageMetadataDocument {
                etag:crate::io::sha256_hex(legacy),value:serde_json::json!({"show":true}),
            })});
            let deleted=fixture.service.execute(cas_req(2,"old.json",Some(crate::io::sha256_hex(legacy)),None)).unwrap();
            assert_eq!(deleted,SessionStorageResponse::Metadata{document:None});
            assert_eq!(fixture.service.execute(read_req("old.json")).unwrap(),deleted);
            assert_eq!(std::fs::read(legacy_path).unwrap(),legacy);
        }
    }
}
