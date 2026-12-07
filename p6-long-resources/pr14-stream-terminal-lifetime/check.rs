pub use proteus_contracts::contracts;
#[path = "stream_owner.rs"]
mod stream_owner;

use std::time::Duration;
use stream_owner::{StreamOwner, StreamOwnerError};
use tokio::sync::oneshot;

#[derive(Debug, PartialEq, Eq)]
enum Reading {
    Sample(u16),
    Finished(u32),
}
fn done(v: &Reading) -> bool {
    matches!(v, Reading::Finished(_))
}

#[tokio::test]
async fn read_cancellation_and_full_fifo_do_not_consume_terminal() {
    tokio::time::timeout(Duration::from_secs(3), async {
        let owner = StreamOwner::<Reading>::default();
        let (start, wait) = oneshot::channel::<()>();
        let (blocked, wait_blocked) = oneshot::channel::<()>();
        let (enqueued, wait_enqueued) = oneshot::channel::<()>();
        let id = owner
            .start(1, |sender| async move {
                wait.await.unwrap();
                sender.send(Reading::Sample(2100)).await.unwrap();
                let mut terminal = Box::pin(sender.send(Reading::Finished(1)));
                assert!(futures_util::poll!(&mut terminal).is_pending());
                blocked.send(()).unwrap();
                terminal.await.unwrap();
                enqueued.send(()).unwrap();
            })
            .unwrap();
        // A caller abandons its own waiting read. The owner is not closed.
        let mut read = Box::pin(owner.next(id, done));
        assert!(futures_util::poll!(&mut read).is_pending());
        drop(read);
        start.send(()).unwrap();
        wait_blocked.await.unwrap();
        assert_eq!(
            owner.next(uuid::Uuid::nil(), done).await,
            Err(StreamOwnerError::ForeignCursor)
        );
        assert_eq!(owner.next(id, done).await, Ok(Reading::Sample(2100)));
        wait_enqueued.await.unwrap();
        assert_eq!(owner.next(id, done).await, Ok(Reading::Finished(1)));
        assert_eq!(owner.next(id, done).await, Err(StreamOwnerError::Inactive));
        assert!(!owner.is_active());
    })
    .await
    .unwrap();
}

#[tokio::test]
async fn queued_terminal_is_not_a_receipt_after_explicit_owner_close() {
    tokio::time::timeout(Duration::from_secs(3), async {
        let owner = StreamOwner::<Reading>::default();
        let (accepted, wait_accepted) = oneshot::channel::<()>();
        let id = owner
            .start(1, |sender| async move {
                sender.send(Reading::Finished(0)).await.unwrap();
                accepted.send(()).unwrap();
            })
            .unwrap();
        wait_accepted.await.unwrap(); // Successful send, no concurrent reader.
        assert!(owner.close().await);
        assert_eq!(owner.next(id, done).await, Err(StreamOwnerError::Inactive));
        assert!(!owner.close().await);
        assert!(matches!(
            owner.start(1, |_| async {}),
            Err(StreamOwnerError::Closed)
        ));
    })
    .await
    .unwrap();
}
