use super::*;
pub(crate) const MAX_RUNNING: usize = 2;
const MAX_PENDING: usize = 512;

pub(crate) struct Request {
    pub chat: WeakEntity<Chat>,
    pub owner: Weak<()>,
    pub key: Key,
    pub ticket: u64,
}

struct Active {
    ticket: u64,
    key: Key,
    owner: Weak<()>,
    cancelled: Arc<AtomicBool>,
}

#[derive(Default)]
pub(crate) struct Queue {
    active: [Option<Active>; MAX_RUNNING],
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
        // This is the existing owner-retirement path, not ordinary
        // admission. Only an actually orphaned job needs a demand scan.
        // A worker never guesses whether another view still needs its key.
        for active in self.active.iter().flatten() {
            if active.owner.strong_count() == 0 {
                let waiting = self.pending.iter().any(|waiting| {
                    waiting.key == active.key && waiting.owner.strong_count() != 0
                });
                active.cancelled.store(!waiting, Ordering::SeqCst);
            }
        }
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
        // A new exact waiter can reuse a successful orphaned decode. Clear
        // cancellation before admitting it; if the worker already stopped
        // at a frame boundary, this ticket still waits and retries normally.
        if let Some(active) = self.active.iter().flatten()
            .find(|active| active.cancelled.load(Ordering::Relaxed) && active.key == request.key)
        {
            if request.owner.strong_count() != 0 {
                active.cancelled.store(false, Ordering::SeqCst);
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
                    .any(|active| active.key == request.key)
        }) else {
            // No eligible job may mean there are dead waiters, not a full queue.
            self.prune_pending();
            return None;
        };
        let request = self.pending.remove(index)?;
        self.active[free] = Some(Active {
            ticket: request.ticket,
            key: request.key.clone(),
            owner: request.owner.clone(),
            cancelled: Arc::new(AtomicBool::new(false)),
        });
        Some(request)
    }

    fn cancellation(&self, ticket: u64) -> Arc<AtomicBool> {
        self.active.iter().flatten().find(|active| active.ticket == ticket)
            .map(|active| Arc::clone(&active.cancelled))
            .expect("thumbnail reservation is active")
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
            .find(|active| active.as_ref().is_some_and(|active| active.ticket == ticket))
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


pub fn verify() {
 let first=Arc::new(());let waiting=Arc::new(());let other=Arc::new(());
 let mut q=Queue::default();
 assert!(q.push(queued(&first,"same",1)));assert!(q.push(queued(&waiting,"same",2)));
 assert_eq!(q.next().unwrap().ticket,1);
 let flag=q.cancellation(1);assert!(!flag.load(Ordering::SeqCst));
 drop(first);q.release_closed();assert!(!flag.load(Ordering::SeqCst));
 drop(waiting);
 let mut wrong=queued(&other,"same",3);wrong.key.connection=2;assert!(q.push(wrong));
 let mut wrong=queued(&other,"same",4);wrong.key.dir.push("different");assert!(q.push(wrong));
 let mut wrong=queued(&other,"same",5);wrong.key.edge*=2;assert!(q.push(wrong));
 q.release_closed();assert!(flag.load(Ordering::SeqCst));
 // wrong scope must not clear the cancel witness.
 let mut wrong=queued(&other,"same",6);wrong.key.connection=3;assert!(q.push(wrong));assert!(flag.load(Ordering::SeqCst));
 // exact late ticket is admitted only after old reservation returns.
 assert!(q.push(queued(&other,"same",7)));assert!(!flag.load(Ordering::SeqCst));
 for i in 3..=6{assert_eq!(q.next().unwrap().ticket,i);q.finish(i);}
 assert!(q.next().is_none());q.finish(1);
 assert_eq!(q.next().unwrap().ticket,7);assert!(!q.cancellation(7).load(Ordering::SeqCst));
 q.release_closed();assert!(!q.cancellation(7).load(Ordering::SeqCst));
 q.finish(7);
 // Capacity rejection cannot clear cancelled on a live exact ticket.
 let dead=Arc::new(());assert!(q.push(queued(&dead,"same",8)));assert_eq!(q.next().unwrap().ticket,8);drop(dead);q.release_closed();
 let flag=q.cancellation(8);assert!(flag.load(Ordering::SeqCst));
 for i in 0..MAX_PENDING{assert!(q.push(queued(&other,&format!("distinct-{i}"),i as u64+100)));}
 assert!(!q.push(queued(&other,"same",9)));assert!(flag.load(Ordering::SeqCst));
 q.finish(8);assert!(!q.take_capacity_wakeup());assert!(q.next().is_some());assert!(q.take_capacity_wakeup());
 println!("queue cancellation owner proof, scope, late retry, capacity, ticket checks PASS");
}
