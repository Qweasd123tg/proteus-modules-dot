use super::*;
pub(crate) const MAX_RUNNING: usize = 2;
const MAX_PENDING: usize = 512;

pub(crate) struct Request {
    pub chat: WeakEntity<Chat>,
    pub owner: Weak<()>,
    pub key: Key,
    pub ticket: u64,
}

#[derive(Default)]
pub(crate) struct Queue {
    active: [Option<(u64, Key)>; MAX_RUNNING],
    pending: VecDeque<Request>,
    capacity_wakeup_needed: bool,
    deferred_drain: bool,
}

impl Queue {
    pub(crate) fn defer_drain(&mut self) -> bool {
        !std::mem::replace(&mut self.deferred_drain, true)
    }

    fn prune_pending(&mut self) {
        self.pending
            .retain(|request| request.owner.strong_count() > 0);
    }

    /// A closed view may be the last one to touch this queue. Release its
    /// waiting keys now, without touching reservations held by active workers.
    pub(crate) fn release_closed(&mut self) {
        self.prune_pending();
        if self.pending.is_empty() {
            self.pending = VecDeque::new();
        }
    }

    pub fn push(&mut self, request: Request) -> bool {
        if self.pending.len() >= MAX_PENDING {
            // A render can queue many image rows at once. Scan for weak
            // owners only if that work could free a needed slot.
            self.prune_pending();
            if self.pending.len() >= MAX_PENDING {
                self.capacity_wakeup_needed = true;
                return false;
            }
        }
        self.pending.push_back(request);
        true
    }

    pub(crate) fn take_capacity_wakeup(&mut self) -> bool {
        if self.capacity_wakeup_needed && self.pending.len() < MAX_PENDING {
            self.capacity_wakeup_needed = false;
            true
        } else {
            false
        }
    }

    fn next(&mut self) -> Option<Request> {
        let free = self.active.iter().position(Option::is_none)?;
        // An exact match may reuse the first worker's cache publication.
        // Skip it for now without blocking unrelated thumbnails behind it.
        let Some(index) = self.pending.iter().position(|request| {
            request.owner.strong_count() > 0
                && !self
                    .active
                    .iter()
                    .flatten()
                    .any(|(_, key)| key == &request.key)
        }) else {
            // No eligible job may mean there are dead waiters, not a full queue.
            self.prune_pending();
            return None;
        };
        let request = self.pending.remove(index)?;
        self.active[free] = Some((request.ticket, request.key.clone()));
        Some(request)
    }

    /// A finished worker still owns its active reservation. An exact waiter
    /// can use that already decoded bitmap without acquiring another worker.
    fn take_waiter(&mut self, key: &Key) -> Option<Request> {
        let index = self
            .pending
            .iter()
            .position(|request| request.owner.strong_count() > 0 && &request.key == key)?;
        self.pending.remove(index)
    }

    fn finish(&mut self, ticket: u64) {
        let slot = self
            .active
            .iter_mut()
            .find(|active| active.as_ref().is_some_and(|(id, _)| *id == ticket))
            .expect("thumbnail reservation must be active until completion");
        *slot = None;
    }
}


pub fn run_distinct(n:usize,owner:&Arc<()>) {
 let mut q=Queue::default();
 for i in 0..n {assert!(q.push(queued(owner,&format!("file-{i}"),i as u64 +1)));}
 for i in 0..n {let r=q.next().unwrap();assert_eq!(r.ticket,i as u64+1);q.finish(r.ticket);}
 assert!(q.next().is_none());
}
fn queued(owner:&Arc<()>,id:&str,ticket:u64)->Request {
 Request{chat:WeakEntity::new_invalid(),owner:Arc::downgrade(owner),key:Key{connection:1,dir:"session".into(),id:id.into(),edge:96},ticket}
}
