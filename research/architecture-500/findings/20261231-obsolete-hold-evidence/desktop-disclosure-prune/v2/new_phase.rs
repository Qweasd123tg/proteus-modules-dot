use super::*;
const BULK_DISCLOSURES: usize = 16;

/// Disclosures toggled a moment ago, keyed by caller-chosen names.
#[derive(Default, Clone)]
struct Toggles {
    entries: HashMap<SharedString, Toggle>,
    animate: Option<bool>,
    // Lower bound on the start of every entry (all use SLOW). A replaced
    // oldest clock may leave an earlier bound, which merely prunes sooner.
    // None on a nonempty map means no certificate, so it must be pruned.
    earliest_start: Option<Instant>,
}

impl Toggles {
    fn running_in(&self, owner: Option<EntityId>, now: Instant) -> bool {
        self.entries
            .values()
            .any(|toggle| toggle.owner == owner && toggle.tween.running(now))
    }

    fn clear(&mut self) {
        self.entries.clear();
        self.earliest_start = None;
    }

    fn prune(&mut self, now: Instant) {
        if self.entries.is_empty() {
            self.earliest_start = None;
            return;
        }
        if self.earliest_start.is_some_and(|at| now.saturating_duration_since(at) < SLOW) {
            return;
        }
        // The only constructor inserts SLOW-duration tweens. Preserve their
        // exact strict boundary and recover a lower bound in the same scan.
        let mut oldest = None::<std::time::Duration>;
        note_scan();
        self.entries.retain(|_, toggle| {
            note_visit();
            let age = toggle.tween.age(now);
            if age >= SLOW {
                return false;
            }
            oldest = Some(oldest.map_or(age, |oldest| oldest.max(age)));
            true
        });
        // For a start later than now, age is zero: reconstructing now is a
        // conservative earlier bound. Failure to represent a bound is unknown.
        self.earliest_start = if self.entries.len() >= BULK_DISCLOSURES {
            oldest.and_then(|age| now.checked_sub(age))
        } else {
            None
        };
    }

    fn insert_at(&mut self, key: SharedString, from: f32, open: bool, owner: Option<EntityId>, at: Instant) {
        // A missing bound stays missing: a first broad scan establishes it.
        self.earliest_start = self.earliest_start.map(|earliest| earliest.min(at));
        self.entries.insert(key, Toggle { tween: Tween::start_at(SLOW, at), from, open, owner });
    }

    // Keep the bulk retention/certificate work out of ordinary click handling.
    #[inline(never)]
    fn record_bulk(&mut self, key: SharedString, open: bool, owner: Option<EntityId>, animate: bool, now: Instant, at: Instant) -> bool {
        self.prune(now);
        if !animate {
            self.entries.remove(&key);
            return false;
        }
        let from = self.entries.get(&key)
            .map(|toggle| toggle.progress(now))
            .unwrap_or(if open { 0. } else { 1. });
        self.insert_at(key, from, open, owner, at);
        true
    }
}

#[derive(Clone, Copy)]
struct Toggle {
    tween: Tween,
    from: f32,
    open: bool,
    owner: Option<EntityId>,
}

impl Toggle {
    fn sample(&self, open: bool, now: Instant) -> Option<f32> {
        (self.open == open && self.tween.running(now)).then(|| self.progress(now))
    }

    fn progress(&self, now: Instant) -> f32 {
        let target = if self.open { 1. } else { 0. };
        self.from + (target - self.from) * ease_in_out_cubic(self.tween.linear(now))
    }
}

fn settle_disclosures(cx: &mut App) {
    if cx.has_global::<Toggles>() {
        let animate = moves(cx) && !cx.reduce_motion();
        let toggles = cx.global_mut::<Toggles>();
        if toggles.animate != Some(animate) {
            toggles.clear();
            toggles.animate = Some(animate);
        }
    }
}
fn record_toggle(key: SharedString, open: bool, owner: Option<EntityId>, cx: &mut App) -> bool {
    let animate = moves(cx) && !cx.reduce_motion();
    let now = cx.sample_at;
    let at = cx.started_at;
    let toggles = cx.default_global::<Toggles>();
    if toggles.animate != Some(animate) {
        toggles.clear();
    }
    toggles.animate = Some(animate);
    if toggles.entries.len() >= BULK_DISCLOSURES {
        return toggles.record_bulk(key, open, owner, animate, now, at);
    }
    // A small map has no certificate; keep the original retain/insert path.

    note_scan();
    toggles
        .entries
        .retain(|_, toggle| { note_visit(); toggle.tween.running(now) });
    if !animate {
        toggles.entries.remove(&key);
        return false;
    }
    let from = toggles
        .entries
        .get(&key)
        .map(|toggle| toggle.progress(now))
        .unwrap_or(if open { 0. } else { 1. });
    toggles.entries.insert(
        key,
        Toggle {
            tween: Tween::start_at(SLOW, at),
            from,
            open,
            owner,
        },
    );
    true
}
pub(super) struct App {
    toggles: Option<Toggles>, seed: RandomState, full: bool, reduce: bool,
    sample_at: Instant, started_at: Instant,
}
impl App {
    pub(super) fn new(start: Instant, seed: RandomState) -> Self {
        Self {toggles: None, seed, full: true, reduce: false, sample_at:start, started_at:start}
    }
    fn reduce_motion(&self)->bool { self.reduce }
    fn default_global<G>(&mut self)->&mut Toggles {
        self.toggles.get_or_insert_with(|| Toggles { entries:HashMap::with_hasher(self.seed.clone()), ..Default::default() })
    }
    fn has_global<G>(&self)->bool { self.toggles.is_some() }
    fn global_mut<G>(&mut self)->&mut Toggles { self.toggles.as_mut().unwrap() }
    pub(super) fn record(&mut self, event:&Event)->bool {
        self.sample_at=event.now;self.started_at=event.at;self.full=event.full;self.reduce=event.reduce;
        if event.settle { settle_disclosures(self); }
        record_toggle(event.key.clone(), event.open, event.owner, self)
    }
    pub(super) fn snap(&self, now:Instant, query:Instant)->Snapshot {
        let Some(t)=&self.toggles else{return Snapshot::default()};
        let mut rows=t.entries.iter().map(|(key,entry)| Row {key:key.clone(),from:entry.from.to_bits(),open:entry.open,
            owner:entry.owner,age:entry.tween.age(query),sample:entry.sample(entry.open,now).map(f32::to_bits),
            end:entry.sample(entry.open,query).map(f32::to_bits)}).collect::<Vec<_>>();
        rows.sort_by(|a,b|a.key.as_ref().cmp(b.key.as_ref()));
        Snapshot {capacity:t.entries.capacity(), rows, animate:t.animate,
            running:[None,Some(id(1)),Some(id(2)),Some(id(99))].map(|owner|t.running_in(owner,now))}
    }
    pub(super) fn digest(&self)->(usize,usize,bool) {
        self.toggles.as_ref().map_or((0,0,false),|t|(t.entries.len(),t.entries.capacity(),t.animate==Some(true)))
    }
}
fn moves(cx:&App)->bool {cx.full}
