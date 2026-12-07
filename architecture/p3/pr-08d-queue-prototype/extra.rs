use crate::bounded_queue::{SendError, channel};
use std::{
    future::Future, num::NonZeroU32, pin::pin, sync::{Arc, atomic::{AtomicUsize, Ordering}},
    task::{Context, Poll, Wake, Waker},
};

fn budget(n: u32) -> NonZeroU32 { NonZeroU32::new(n).unwrap() }

#[tokio::test]
async fn cancelling_partial_budget_wait_immediately_admits_other_item() {
    let (mut tx, mut rx) = channel(3, budget(10));
    tx.send("four").await.unwrap(); // exactly six compact JSON bytes, leaving four
    {
        let mut oversized = pin!(tx.send("abcdefghijklmnop")); // charged ten
        assert!(futures_util::poll!(&mut oversized).is_pending());
    }
    // No dequeue before this poll: a leaked slot/permit must not block four bytes.
    {
        let mut small = pin!(tx.send("ab"));
        assert!(matches!(futures_util::poll!(&mut small), Poll::Ready(Ok(()))));
    }
    drop(tx);
    assert_eq!(rx.recv().await, Some("four"));
    assert_eq!(rx.recv().await, Some("ab"));
    assert!(rx.recv().await.is_none());
}

#[tokio::test]
async fn dequeued_oversize_is_caller_owned_and_no_longer_charged() {
    let (mut tx, mut rx) = channel(2, budget(8));
    let a = "A".repeat(64);
    let b = "B".repeat(128);
    tx.send(a).await.unwrap();
    let mut pending = pin!(tx.send(b));
    assert!(futures_util::poll!(&mut pending).is_pending());
    let held = rx.recv().await.unwrap();
    assert!(matches!(futures_util::poll!(&mut pending), Poll::Ready(Ok(()))));
    let next = rx.recv().await.unwrap();
    assert_eq!(held.as_bytes(), &[b'A';64]);
    assert_eq!(next.as_bytes(), &[b'B';128]);
}

struct Counter(AtomicUsize);
impl Wake for Counter {
    fn wake(self: Arc<Self>) { self.0.fetch_add(1, Ordering::Relaxed); }
    fn wake_by_ref(self: &Arc<Self>) { self.0.fetch_add(1, Ordering::Relaxed); }
}

#[tokio::test]
async fn receiver_drop_calls_registered_waker_then_blocked_send_returns_closed() {
    let (mut tx, rx) = channel(2, budget(8));
    tx.send("queued").await.unwrap(); // takes all bytes, not all slots
    let counter = Arc::new(Counter(AtomicUsize::new(0)));
    let waker = Waker::from(Arc::clone(&counter));
    let mut cx = Context::from_waker(&waker);
    let mut pending = pin!(tx.send("also large"));
    assert!(pending.as_mut().poll(&mut cx).is_pending());
    let before = counter.0.load(Ordering::Relaxed);
    drop(rx);
    assert!(counter.0.load(Ordering::Relaxed) > before);
    assert!(matches!(pending.as_mut().poll(&mut cx), Poll::Ready(Err(SendError::Closed))));
}
