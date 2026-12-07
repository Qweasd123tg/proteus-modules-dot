//! Source-only prototype for the existing Workflow pump's sole item queue.
//! Charges the compact JSON payload size, not Rust heap or whole RPC-frame size.

use std::{num::NonZeroU32, sync::Arc};

use serde::Serialize;
use tokio::sync::{OwnedSemaphorePermit, Semaphore, mpsc};

struct Entry<T> {
    item: T,
    _bytes: OwnedSemaphorePermit,
}

// Not Clone: the pump may have at most one send in flight.
pub(super) struct Sender<T> {
    items: mpsc::Sender<Entry<T>>,
    bytes: Arc<Semaphore>,
    byte_limit: NonZeroU32,
}

pub(super) struct Receiver<T>(mpsc::Receiver<Entry<T>>);

#[derive(Debug)]
pub(super) enum SendError {
    Closed,
    Encode(serde_json::Error),
}

pub(super) fn channel<T>(item_limit: usize, byte_limit: NonZeroU32) -> (Sender<T>, Receiver<T>) {
    let (sender, receiver) = mpsc::channel(item_limit);
    (
        Sender {
            items: sender,
            bytes: Arc::new(Semaphore::new(byte_limit.get() as usize)),
            byte_limit,
        },
        Receiver(receiver),
    )
}

fn byte_charge(item: &impl Serialize, limit: NonZeroU32) -> Result<u32, SendError> {
    let len = crate::json_size::exact_encoded_len(item).map_err(SendError::Encode)?;
    // An oversized item takes the entire budget, so it is admitted alone.
    Ok(len.clamp(1, limit.get() as usize) as u32)
}

impl<T: Serialize> Sender<T> {
    /// If this future is dropped before admission, so are the item and reservations.
    pub(super) async fn send(&mut self, item: T) -> Result<(), SendError> {
        let slot = self.items.reserve().await.map_err(|_| SendError::Closed)?;
        let charge = byte_charge(&item, self.byte_limit)?;
        let bytes = tokio::select! {
            biased;
            _ = self.items.closed() => return Err(SendError::Closed),
            permit = Arc::clone(&self.bytes).acquire_many_owned(charge) => {
                permit.map_err(|_| SendError::Closed)?
            }
        };
        slot.send(Entry { item, _bytes: bytes });
        Ok(())
    }
}

impl<T> Receiver<T> {
    /// Release the queue's charge when ownership passes to the callback layer.
    pub(super) async fn recv(&mut self) -> Option<T> {
        self.0.recv().await.map(|entry| entry.item)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        pin::pin,
        sync::atomic::{AtomicUsize, Ordering},
        task::Poll,
    };

    fn budget(bytes: u32) -> NonZeroU32 {
        NonZeroU32::new(bytes).unwrap()
    }

    #[test]
    fn charges_compact_json_including_utf8_and_escapes() {
        assert_eq!(
            byte_charge(&"\n🦀", budget(30)).unwrap(),
            "\"\\n🦀\"".len() as u32,
        );
        assert_eq!(byte_charge(&"\n🦀", budget(7)).unwrap(), 7);
    }

    #[tokio::test]
    async fn item_limit_applies_even_when_bytes_are_available() {
        let (mut tx, mut rx) = channel(1, budget(512));
        tx.send("first").await.unwrap();
        let mut second = pin!(tx.send("second"));
        assert!(futures_util::poll!(&mut second).is_pending());
        assert_eq!(rx.recv().await, Some("first"));
        assert!(matches!(futures_util::poll!(&mut second), Poll::Ready(Ok(()))));
        assert_eq!(rx.recv().await, Some("second"));
    }

    #[tokio::test]
    async fn byte_limit_is_inclusive_and_oversized_item_is_admitted_alone() {
        let (mut tx, mut rx) = channel(4, budget(13));
        tx.send("left").await.unwrap(); // 6 bytes with quotes
        {
            let mut right = pin!(tx.send("right")); // 7 bytes with quotes
            assert!(matches!(futures_util::poll!(&mut right), Poll::Ready(Ok(()))));
        }
        let oversized = "oversized completed item";
        {
            let mut sending = pin!(tx.send(oversized));
            assert!(futures_util::poll!(&mut sending).is_pending());
            assert_eq!(rx.recv().await, Some("left"));
            assert!(futures_util::poll!(&mut sending).is_pending());
            assert_eq!(rx.recv().await, Some("right"));
            assert!(matches!(futures_util::poll!(&mut sending), Poll::Ready(Ok(()))));
        }
        let terminal = "oversized terminal response";
        {
            let mut sending = pin!(tx.send(terminal));
            assert!(futures_util::poll!(&mut sending).is_pending());
            assert_eq!(rx.recv().await, Some(oversized));
            assert!(matches!(futures_util::poll!(&mut sending), Poll::Ready(Ok(()))));
        }
        drop(tx);
        assert_eq!(rx.recv().await, Some(terminal));
        assert!(rx.recv().await.is_none());
    }

    struct Tracked {
        text: &'static str,
        drops: Arc<AtomicUsize>,
    }

    impl Serialize for Tracked {
        fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
            serializer.serialize_str(self.text)
        }
    }

    impl Drop for Tracked {
        fn drop(&mut self) {
            self.drops.fetch_add(1, Ordering::Relaxed);
        }
    }

    #[tokio::test]
    async fn cancelling_a_byte_wait_drops_held_item_and_releases_slot() {
        let (mut tx, mut rx) = channel(2, budget(8));
        let drops = Arc::new(AtomicUsize::new(0));
        let tracked = |text| Tracked {
            text,
            drops: Arc::clone(&drops),
        };
        tx.send(tracked("queued")).await.unwrap();
        {
            let mut pending = pin!(tx.send(tracked("pending")));
            assert!(futures_util::poll!(&mut pending).is_pending());
            assert_eq!(drops.load(Ordering::Relaxed), 0);
        }
        assert_eq!(drops.load(Ordering::Relaxed), 1);
        assert_eq!(tx.items.capacity(), 1);
        drop(rx.recv().await.unwrap());
        assert_eq!(tx.bytes.available_permits(), 8);
        tx.send(tracked("again")).await.unwrap();
        drop(rx);
        assert_eq!(drops.load(Ordering::Relaxed), 3);
        assert_eq!(tx.bytes.available_permits(), 8);
    }

    #[tokio::test]
    async fn dropping_receiver_wakes_a_byte_wait_as_closed() {
        let (mut tx, rx) = channel(2, budget(8));
        tx.send("queued").await.unwrap();
        let mut pending = pin!(tx.send("not admitted"));
        assert!(futures_util::poll!(&mut pending).is_pending());
        drop(rx);
        assert!(matches!(
            futures_util::poll!(&mut pending),
            Poll::Ready(Err(SendError::Closed)),
        ));
    }

    #[tokio::test]
    async fn encoder_error_never_admits_item_or_leaks_a_slot() {
        struct Reject;
        impl Serialize for Reject {
            fn serialize<S: serde::Serializer>(&self, _: S) -> Result<S::Ok, S::Error> {
                Err(serde::ser::Error::custom("fixture rejected"))
            }
        }
        let (mut tx, mut rx) = channel(1, budget(8));
        match tx.send(Reject).await {
            Err(SendError::Encode(error)) => assert_eq!(error.to_string(), "fixture rejected"),
            _ => panic!("expected a serialization error"),
        }
        assert_eq!(tx.items.capacity(), 1);
        assert_eq!(tx.bytes.available_permits(), 8);
        drop(tx);
        assert!(rx.recv().await.is_none());
    }
}
