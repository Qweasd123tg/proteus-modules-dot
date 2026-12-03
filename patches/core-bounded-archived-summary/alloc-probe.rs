
#[cfg(target_os = "linux")]
mod temporary_summary_allocator_probe {
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicUsize, Ordering::Relaxed},
    };

    struct Meter;
    static LIVE: AtomicUsize = AtomicUsize::new(0);
    static PEAK: AtomicUsize = AtomicUsize::new(0);
    #[global_allocator]
    static ALLOC: Meter = Meter;
    unsafe impl GlobalAlloc for Meter {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            let p = unsafe { System.alloc(layout) };
            if !p.is_null() {
                let now = LIVE.fetch_add(layout.size(), Relaxed) + layout.size();
                PEAK.fetch_max(now, Relaxed);
            }
            p
        }
        unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
            LIVE.fetch_sub(layout.size(), Relaxed);
            unsafe { System.dealloc(p, layout) };
        }
    }

    fn measured<T>(f: impl FnOnce() -> T) -> (T, usize, usize) {
        let start = LIVE.load(Relaxed);
        PEAK.store(start, Relaxed);
        let result = f();
        (result, PEAK.load(Relaxed).saturating_sub(start), LIVE.load(Relaxed).saturating_sub(start))
    }

    #[tokio::test]
    async fn measure_archive_summary_heap_probe() {
        use crate::{core::SessionStore, domain::{new_session_id, new_thread_id},
            model_standard::{CanonicalMessage, MessageRole}};
        let root = tempfile::tempdir().unwrap();
        let cwd = tempfile::tempdir().unwrap();
        let store = SessionStore::new(crate::test_support::storage(cwd.path()), root.path(), cwd.path(), new_session_id()).unwrap();
        let thread = new_thread_id();
        for i in 0..16 {
            let batch: Vec<_> = (0..128).map(|j| CanonicalMessage::text(MessageRole::User, format!("{i:02}-{j:03} {}", "x".repeat(4090)))).collect();
            store.append_history(thread, None, &batch).await.unwrap();
        }
        let model = store.project_read_model(|snapshot| crate::app_server::journal_transcript_from_source(snapshot, None)).unwrap();
        let reference = model.transcript.len();
        drop(model);
        let revision = crate::core::session_read_cache::SourceFingerprint::try_read(&store).unwrap().revision().unwrap();
        let precise = |rows: &[proteus_contracts::app_protocol::AppTranscriptMessage]| {
            (rows.len(), proteus_session_semantics::session_preview::from_text_rows(rows, |row|row.role=="user", |row| &row.text))
        };
        for reverse in [false, true, false, true] {
            let mut samples = [None, None];
            for trial in [reverse, !reverse] {
                let (summary, peak, retained) = if trial {
                    let ((count, preview), peak, retained) = measured(|| store.saved_transcript_summary(&revision).unwrap());
                    ((count, preview.finish()), peak, retained)
                } else {
                    let (archive, peak, retained) = measured(|| store.saved_transcript(&revision).unwrap());
                    (precise(&archive), peak, retained)
                };
                assert_eq!(summary.0, reference);
                samples[trial as usize] = Some((summary, peak, retained));
            }
            let (before, a_peak, a_retained) = samples[0].take().unwrap();
            let (after, b_peak, b_retained) = samples[1].take().unwrap();
            assert_eq!(before, after);
            println!("rows={} peak={a_peak}->{b_peak} retained={a_retained}->{b_retained}", before.0);
        }
    }
}
