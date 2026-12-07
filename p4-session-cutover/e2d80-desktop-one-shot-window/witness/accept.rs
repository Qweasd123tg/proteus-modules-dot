//! Test-only backend for the exact extracted app-owned job. The synthetic
//! click, dropped observer and counter are not GPUI, HTTP or durable storage.
//! owned_send_job.rs is mechanically extracted by prepare.py, not handwritten.
#![cfg(test)]

use std::{
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
        mpsc::{self, RecvTimeoutError},
    },
    thread,
    time::Duration,
};

include!("owned_send_job.rs");

const LIMIT: Duration = Duration::from_secs(4);
const NO_PREMATURE_JOIN: Duration = Duration::from_millis(120);

#[test]
fn closing_before_send_burns_the_slot_without_work() {
    let mut app = OwnedSendJob::Available;
    app.close_and_join().expect("close without an owned task");
    app.close_and_join().expect("close is already finished");
    assert!(
        app.start(|| panic!("a closed empty slot must not run"))
            .is_err(),
        "late click after close was admitted",
    );
}

#[test]
fn one_click_owns_one_job_and_next_click_cannot_enqueue() {
    let (ran, wait_ran) = mpsc::channel();
    let (release, resume) = mpsc::channel();
    let mut app = OwnedSendJob::Available;
    let calls = Arc::new(AtomicUsize::new(0));
    let before = Arc::clone(&calls);
    app.start(move || {
        before.fetch_add(1, Ordering::SeqCst);
        ran.send(()).expect("fixture start witness");
        resume.recv_timeout(LIMIT).expect("fixture completion gate");
    })
    .expect("first valid click");
    wait_ran.recv_timeout(LIMIT).expect("first job running");
    let attempted = Arc::clone(&calls);
    let duplicate = app.start(move || {
        attempted.fetch_add(100, Ordering::SeqCst);
    });
    release.send(()).expect("release first click");
    app.close_and_join().expect("join owner");
    assert!(
        duplicate.is_err(),
        "duplicate accepted while first job blocked"
    );
    assert!(
        app.start(|| panic!("closed slot must not relaunch"))
            .is_err(),
        "finished job was replayable",
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[test]
fn window_drops_observer_while_job_runs_app_close_still_joins() {
    let (ran, wait_ran) = mpsc::channel();
    let (release, resume) = mpsc::channel();
    // The only window-side ownership is this receiver; an app owner keeps the
    // actual JoinHandle. Dropping the receiver must neither cancel nor replay it.
    let (paint, window) = mpsc::channel();
    let calls = Arc::new(AtomicUsize::new(0));
    let counts = Arc::clone(&calls);
    let mut app = OwnedSendJob::Available;
    app.start(move || {
        ran.send(()).expect("fixture worker running");
        resume
            .recv_timeout(LIMIT)
            .expect("release blocked operation");
        counts.fetch_add(1, Ordering::SeqCst);
        assert!(paint.send("not delivered to a closed window").is_err());
    })
    .expect("app started exactly one send");
    wait_ran
        .recv_timeout(LIMIT)
        .expect("window closes during live send");
    drop(window);

    let (entered, wait_entered) = mpsc::channel();
    let (returned, wait_returned) = mpsc::channel();
    let after = Arc::clone(&calls);
    let closer = thread::spawn(move || {
        entered.send(()).expect("close requested on app owner");
        let ok = app.close_and_join().is_ok();
        let committed = after.load(Ordering::SeqCst);
        let retry = app
            .start(|| panic!("window closure must not reset the slot"))
            .is_ok();
        returned.send((ok, committed, retry)).expect("close result");
    });
    wait_entered
        .recv_timeout(LIMIT)
        .expect("close path entered");
    let early = wait_returned.recv_timeout(NO_PREMATURE_JOIN);
    // Release independently even when the result was too early; no leaked job
    // if a faulty implementation drops its JoinHandle instead of joining it.
    release.send(()).expect("release observed in-flight worker");
    closer.join().expect("closing thread completed");
    assert_eq!(
        early,
        Err(RecvTimeoutError::Timeout),
        "app shutdown returned before work left"
    );
    assert_eq!(
        wait_returned.recv_timeout(LIMIT).expect("close completed"),
        (true, 1, false),
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}

#[test]
fn a_panicking_worker_is_joined_and_not_retried() {
    let mut app = OwnedSendJob::Available;
    let writes = Arc::new(AtomicUsize::new(0));
    let effect = Arc::clone(&writes);
    app.start(move || {
        effect.fetch_add(1, Ordering::SeqCst);
        panic!("injected failure after synthetic effect before UI reply");
    })
    .expect("synthetic worker launched");
    let panic = app
        .close_and_join()
        .expect_err("a panic must not be reported as joined cleanly");
    assert_eq!(
        panic.downcast_ref::<&str>().copied(),
        Some("injected failure after synthetic effect before UI reply")
    );
    assert!(
        app.start(|| panic!("a panicking job must not restore its send slot"))
            .is_err()
    );
    assert_eq!(writes.load(Ordering::SeqCst), 1);
}
