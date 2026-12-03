use proteus_contracts::app_protocol::{AppTranscriptBase, AppTranscriptMessage, AppTranscriptPage, http::ResumeUpdate};
use std::{alloc::{GlobalAlloc, Layout, System}, path::Path, sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed}};

struct Meter;
static MEASURE: AtomicBool = AtomicBool::new(false);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static REQUESTS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
#[global_allocator]
static ALLOC: Meter = Meter;
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let output = unsafe { System.alloc(l) };
        if !output.is_null() && MEASURE.load(Relaxed) {
            REQUESTS.fetch_add(1, Relaxed);
            BYTES.fetch_add(l.size(), Relaxed);
            PEAK.fetch_max(LIVE.fetch_add(l.size(), Relaxed) + l.size(), Relaxed);
        }
        output
    }
    unsafe fn dealloc(&self, ptr: *mut u8, l: Layout) {
        if MEASURE.load(Relaxed) { LIVE.fetch_sub(l.size(), Relaxed); }
        unsafe { System.dealloc(ptr, l) }
    }
}
fn measure<T>(f: impl FnOnce() -> T) -> (T, (usize, usize, usize)) {
    for meter in [&LIVE, &PEAK, &REQUESTS, &BYTES] { meter.store(0, Relaxed); }
    MEASURE.store(true, Relaxed);
    let result = f();
    MEASURE.store(false, Relaxed);
    (result, (PEAK.load(Relaxed), REQUESTS.load(Relaxed), BYTES.load(Relaxed)))
}

fn data(size: usize) -> AppTranscriptPage {
    AppTranscriptPage {
        revision: "current".into(),
        start: 100,
        total: 150,
        messages: (100..150).map(|i| AppTranscriptMessage {
            message_id: None, timestamp_ms: Some(i), phase: None, role: "user".into(),
            text: format!("{i}: {} \n \" Привет", "a".repeat(size)),
            images: Vec::new(), tool: None, subagent: None, streaming: false,
        }).collect(),
        base: Some(AppTranscriptBase { revision: "prior".into(), common_prefix: 100 }),
    }
}
fn main() {
    let dir = Path::new("/synthetic/owner");
    for size in [1024, 32768] {
        // Before: keep the live page and send an owned clone into the encoder.
        let old = data(size);
        let (bytes, before) = measure(|| {
            resume_line(&ResumeUpdate::History {
                session_dir: dir.to_owned(),
                page: old.clone(),
            }).unwrap()
        });
        let new = data(size);
        let row_ptr = new.messages.as_ptr();
        let text_ptr = new.messages[0].text.as_ptr();
        let (tx, mut rx) = tokio::sync::oneshot::channel();
        let (new, after) = measure(|| send_resume_history(tx, dir, new));
        let received = rx.try_recv().unwrap();
        assert_eq!(bytes, received);
        assert_eq!(new.messages.as_ptr(), row_ptr);
        assert_eq!(new.messages[0].text.as_ptr(), text_ptr);
        println!("payload={size} rows=50 wire={} before={before:?} after={after:?}", received.len());
    }
}
fn send_resume_history(
    sender: tokio::sync::oneshot::Sender<bytes::Bytes>,
    dir: &Path,
    page: AppTranscriptPage,
) -> AppTranscriptPage {
    use proteus_contracts::app_protocol::http::ResumeUpdate;

    if sender.is_closed() {
        return page;
    }
    // The HTTP frame owns encoded bytes only. The live transcript keeps
    // the same message allocations after the temporary wire envelope.
    let update = ResumeUpdate::History {
        session_dir: dir.to_owned(),
        page,
    };
    if let Ok(line) = resume_line(&update) {
        let _ = sender.send(line);
    }
    let ResumeUpdate::History { page, .. } = update else {
        unreachable!("only a history envelope was built");
    };
    page
}

fn resume_line(
    update: &proteus_contracts::app_protocol::http::ResumeUpdate,
) -> serde_json::Result<bytes::Bytes> {
    let mut payload = serde_json::to_vec(update)?;
    payload.push(b'\n');
    Ok(payload.into())
}

