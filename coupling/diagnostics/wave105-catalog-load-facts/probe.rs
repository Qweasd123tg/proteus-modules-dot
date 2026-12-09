
#[cfg(test)]
mod w105_oracle {
    use super::*;
    use crate::tests::{Fixture, backends, text};
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static COUNTING: AtomicBool = AtomicBool::new(false);
    static COUNT: AtomicUsize = AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            if COUNTING.load(Relaxed) {
                COUNT.fetch_add(1, Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    #[test]
    fn cold_disk_hit_returns_fresh_descriptor_without_reading_records() {
        for kind in backends() {
            let mut fixture = Fixture::new(kind);
            fixture.append(vec![text("quoter's 🦀 title"), text("second")]);
            fixture.service.execute(SessionStorageRequest::ReleaseWriter {
                lease: fixture.lease.clone(),
            }).unwrap();
            let req = SessionStorageRequest::List {
                config_root: fixture.root.path().to_owned(),
                workspace_path: None,
                audit: false,
            };
            let expected = fixture.service.execute(req.clone()).unwrap();
            let dir = fixture.descriptor.local_path.as_deref().unwrap();
            let path = dir.join(FILE);
            let original = std::fs::read(&path).unwrap();
            let Envelope { data: mut index, .. } = serde_json::from_slice(&original).unwrap();
            // A checksum-valid old descriptor does not own UI-visible current fields.
            index.summary.descriptor.created_at_ms = 13;
            index.summary.descriptor.updated_at_ms = 37;
            index.summary.descriptor.local_path = Some(PathBuf::from("stale/record"));
            let with_old_descriptor = encode(&index).unwrap();
            std::fs::write(&path, &with_old_descriptor).unwrap();
            let mut prev = None;
            for i in 0..5 {
                let storage = StorageService::new(kind);
                crate::diagnostics::reset();
                COUNT.store(0, Relaxed);
                let cold_request = req.clone();
                COUNTING.store(true, Relaxed);
                let actual = storage.execute(cold_request).unwrap();
                COUNTING.store(false, Relaxed);
                let count = COUNT.load(Relaxed);
                assert_eq!(crate::diagnostics::get().decoded, 0);
                assert_eq!(actual, expected);
                assert_eq!(std::fs::read(&path).unwrap(), with_old_descriptor);
                if let Some(prev) = prev {
                    assert_eq!(prev, count);
                } else {
                    prev = Some(count);
                }
                println!("{} run {}: alloc={count} decoded=0 response+v1 bytes unchanged", dir.join(kind.description_path(Path::new("")).file_name().unwrap()).file_name().unwrap().to_string_lossy(), i + 1);
            }
        }
    }
}
