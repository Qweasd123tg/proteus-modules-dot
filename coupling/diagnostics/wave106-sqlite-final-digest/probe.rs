
#[cfg(test)]
mod w106_oracle {
    use super::*;
    use crate::tests::{Fixture, text};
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
            if layout.size() == 64 && COUNTING.load(Relaxed) {
                COUNT.fetch_add(1, Relaxed);
            }
            unsafe { System.alloc(layout) }
        }
        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    fn measured<T>(work: impl FnOnce() -> T) -> (T, usize) {
        COUNT.store(0, Relaxed);
        COUNTING.store(true, Relaxed);
        let outcome = work();
        COUNTING.store(false, Relaxed);
        (outcome, COUNT.load(Relaxed))
    }

    #[test]
    fn end_checks_keep_exact_text_semantics_without_allocating_another_digest() {
        let mut fixture = Fixture::new(crate::BackendKind::Sqlite);
        fixture.append(vec![text("user synthetic α")]);
        fixture.append(vec![text("user synthetic β")]);
        let dir = fixture.descriptor.local_path.as_deref().unwrap();
        let id = fixture.descriptor.session.session_id;
        let (conn, end) = open_source(dir, id).unwrap();
        let mut source = snapshot_source(conn, id, end, None).unwrap();
        let original = source.fingerprint.clone();
        assert_ne!(original, original.to_uppercase());
        assert_ne!(original, "0".repeat(64));
        assert_eq!(end, 2);

        let mut expected = Vec::new();
        while let Some(row) = source.next().unwrap() {
            expected.push(row);
        }
        assert_eq!(expected.len(), 2);

        for (label, stamp) in [
            ("exact", original.clone()),
            ("uppercase", original.to_uppercase()),
            ("other", "0".repeat(64)),
            ("short", original[..63].into()),
            ("unicode", "λ".repeat(32)),
        ] {
            source.reset().unwrap();
            for row in &expected {
                assert_eq!(&source.next().unwrap().unwrap(), row);
            }
            source.fingerprint = stamp;
            let (direct, direct_alloc) = measured(|| source.next());
            source.reset().unwrap();
            let mut seen=Vec::with_capacity(expected.len());
            let (bulk, bulk_alloc) = measured(|| source.try_visit_rows(None, &mut |row, _| {
                seen.push(row);
                Ok(())
            }));
            assert_eq!(seen, expected);
            assert_eq!(source.fingerprint(), source.fingerprint);
            assert_eq!(source.consumed_fingerprint(), original);
            if label=="exact" {
                assert!(direct.unwrap().is_none());
                assert!(bulk.unwrap());
            } else {
                assert_eq!(direct.unwrap_err().to_string(), "SQLite snapshot prefix changed");
                assert_eq!(bulk.unwrap_err().to_string(), "SQLite snapshot prefix changed");
            }
            println!("{label}: seek EOF alloc64={direct_alloc}; bulk EOF alloc64={bulk_alloc}; rows/digest/error exact");
        }
    }
}
