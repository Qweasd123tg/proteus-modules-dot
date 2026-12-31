#![allow(dead_code,unused_imports)]
use opencode_api::generated::*;
mod messages {#[derive(Debug,Clone,Copy,PartialEq,Eq,Hash)]pub(crate) enum StreamPart{Text(i64),Reasoning(i64)}}
#[derive(Debug)]enum Mail{ Batch(Vec<payload::Payload>,Option<bool>), Online(bool) }
impl Mail{fn events(&self)->usize{match self{Self::Batch(v,_)=>v.len(),_=>0}}fn bytes(&self)->usize{match self{Self::Batch(v,_)=>v.iter().map(|p|p.1).sum(),_=>0}}}
struct Remote;impl Remote{fn try_send(&self,m:Mail)->Result<(),Option<Mail>>{Err(Some(m))}}

mod core {use opencode_api::generated::*;use crate::messages::StreamPart;
#[derive(Clone, Copy)]
pub(crate) enum Delta<'a> {
    Fragment { session: &'a str, message: &'a str, part: StreamPart, delta: &'a str },
    ToolInput { session: &'a str, message: &'a str, tool: &'a str, delta: &'a str },
    Compaction { session: &'a str, text: &'a str },
}

impl<'a> Delta<'a> {
    /// The delta `event` is, if it is one.
    pub(crate) fn of(event: &'a V2Event) -> Option<Self> {
        Some(match event {
            V2Event::SessionTextDelta(event) => {
                let data = &event.data;
                Delta::Fragment {
                    part: StreamPart::Text(data.ordinal),
                    session: data.session_id.as_str(),
                    message: data.assistant_message_id.as_str(),
                    delta: &data.delta,
                }
            }
            V2Event::SessionReasoningDelta(event) => {
                let data = &event.data;
                Delta::Fragment {
                    part: StreamPart::Reasoning(data.ordinal),
                    session: data.session_id.as_str(),
                    message: data.assistant_message_id.as_str(),
                    delta: &data.delta,
                }
            }
            V2Event::SessionToolInputDelta(event) => {
                let data = &event.data;
                Delta::ToolInput {
                    session: data.session_id.as_str(),
                    message: data.assistant_message_id.as_str(),
                    tool: &data.id,
                    delta: &data.delta,
                }
            }
            V2Event::SessionCompactionDelta(event) => {
                Delta::Compaction { session: event.data.session_id.as_str(), text: &event.data.text }
            }
            _ => return None,
        })
    }
}}
mod payload {
//! The events as the connection hands them to the store. The connection decodes each event, as the stream's reader
//! did, except the streaming deltas, which nothing keeps: a delta that no listener wants, and whose strings have no
//! escape, it checks once, through a view that borrows its strings, and keeps their locations in the original JSON.
//! The store reads those slices directly. A listener that arrives meanwhile can still decode the original event.

use std::borrow::Cow;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use opencode_api::de::{Raw, Str};
use opencode_api::events::Event;
use opencode_api::generated::*;
use opencode_api::sse;

use crate::core::Delta;



/// An event as the store's connection hands it over: decoded, or the JSON of a delta that the connection checked; and
/// the bytes of JSON it was read from, none for an event made in process.
#[derive(Debug)]
pub struct Payload(pub(crate) Kind, pub(crate) usize);

// The event unboxed, as the connection's batches held events before: a box would cost an allocation per event.
#[allow(clippy::large_enum_variant)]
#[derive(Debug)]
pub(crate) enum Kind {
    Hot(Hot, Checked),
    Event(V2Event),
    // Only edits accepted by a head read become shared. The batch still owns
    // one reference until its post-flush signal listeners have been checked.
    Retained(Arc<V2Event>),
    Moving,
}

impl From<V2Event> for Payload {
    fn from(event: V2Event) -> Self {
        Self(Kind::Event(event), 0)
    }
}

impl Event for Payload {
    fn connected(&self) -> bool {
        matches!(&self.0, Kind::Event(event) if event.connected())
    }

    /// Joins decoded deltas, preserving the source bytes charged to the mailbox.
    fn merge(&mut self, next: &Self) -> bool {
        let merged = match (&mut self.0, &next.0) {
            (Kind::Event(last), Kind::Event(next)) => last.merge(next),
            _ => false,
        };
        if merged {
            self.1 += next.1;
        }
        merged
    }
}

/// Whether a listener of the store wants the deltas as owned events, which its connection then decodes. The store sets
/// it as listeners come and go; one that comes meanwhile gets the deltas decoded where they are applied.
#[derive(Debug, Clone, Default)]
pub struct Wanted(Arc<AtomicBool>);

impl Wanted {
    fn deltas(&self) -> bool {
        self.0.load(Ordering::Relaxed)
    }

    /// Sets whether the deltas are wanted.
    pub(crate) fn set(&self, wanted: bool) {
        self.0.store(wanted, Ordering::Relaxed);
    }
}

impl Payload {
    /// Reads one event's payload, its `data:` text, as the stream's reader decodes it, with the same error when it does
    /// not decode. A delta, when `wanted` does not want the deltas and its strings have no escape, is checked once,
    /// through the view that borrows its strings. Its byte coordinates then outlive that view.
    pub fn read(text: String, wanted: &Wanted) -> Result<Self, sse::Error> {
        let hot = Hot::of(&text);
        if let Some(hot) = hot
            && !wanted.deltas()
            && let Some(fields) = hot.checked(&text)
        {
            let bytes = text.len();
            return Ok(Self(Kind::Hot(hot, Checked { text, fields }), bytes));
        }
        decode(&text, hot).map(|event| Self(Kind::Event(event), text.len()))
    }

    /// The event, decoded in place if it is JSON; `None` for JSON that does not decode, which [`Payload::read`] did
    /// not let through.
    pub(crate) fn event(&mut self) -> Option<&mut V2Event> {
        if let Kind::Hot(hot, checked) = &self.0 {
            self.0 = Kind::Event(decode(&checked.text, Some(*hot)).ok()?);
        }
        match &mut self.0 {
            Kind::Event(event) => Some(event),
            Kind::Retained(event) => Some(Arc::make_mut(event)),
            Kind::Hot(..) | Kind::Moving => None,
        }
    }

    /// Retain a decoded edit without copying its payload.
    pub(crate) fn share_edit(&mut self) -> &Arc<V2Event> {
        if !matches!(self.0, Kind::Retained(_)) {
            let Kind::Event(event) = std::mem::replace(&mut self.0, Kind::Moving) else {
                unreachable!("retaining requires a decoded event");
            };
            self.0 = Kind::Retained(Arc::new(event));
        }
        let Kind::Retained(event) = &self.0 else { unreachable!("edit was retained") };
        event
    }

    /// The streaming delta it holds, decoded in place; `None` for any other event.
    pub(crate) fn delta(&mut self) -> Option<&mut V2Event> {
        self.event().filter(|event| Delta::of(event).is_some())
    }
}

/// Decodes the event `text` holds, as the stream's reader does; `hot` says whether it is one of those, and which. That
/// reader checks the whole text, reads its tag, then decodes the member the tag names; this decodes that member at
/// once, and leaves text it cannot decode to that reader, for the same event or the same error.
fn decode(text: &str, hot: Option<Hot>) -> Result<V2Event, sse::Error> {
    let event = match hot {
        Some(Hot::Text) => serde_json::from_str(text).map(V2Event::SessionTextDelta),
        Some(Hot::Reasoning) => serde_json::from_str(text).map(V2Event::SessionReasoningDelta),
        Some(Hot::ToolInput) => serde_json::from_str(text).map(V2Event::SessionToolInputDelta),
        Some(Hot::Compaction) => serde_json::from_str(text).map(V2Event::SessionCompactionDelta),
        None => V2Event::from_raw(&Raw::Text(Cow::Borrowed(text))),
    };
    event.or_else(|_| sse::decode(text))
}

/// The events a view decodes: the streaming deltas, which nothing keeps.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Hot {
    Text,
    Reasoning,
    ToolInput,
    Compaction,
}

impl Hot {
    /// The one `text` holds, read from its tag alone; `None` for any other event.
    fn of(text: &str) -> Option<Self> {
        Some(match Raw::Text(Cow::Borrowed(text)).field("type").as_str()? {
            "session.text.delta" => Self::Text,
            "session.reasoning.delta" => Self::Reasoning,
            "session.tool.input.delta" => Self::ToolInput,
            "session.compaction.delta" => Self::Compaction,
            _ => return None,
        })
    }

    /// Validates the same borrowed view as before, retaining only the fields that apply a delta.
    fn checked(self, text: &str) -> Option<Fields> {
        match self {
            Self::Text => {
                let view: SessionTextDeltaView = serde_json::from_str(text).ok()?;
                view.borrowed().then(|| Fields::fragment(text, &view.data)).flatten()
            }
            Self::Reasoning => {
                let view: SessionReasoningDeltaView = serde_json::from_str(text).ok()?;
                view.borrowed().then(|| Fields::fragment(text, &view.data)).flatten()
            }
            Self::ToolInput => {
                let view: SessionToolInputDeltaView = serde_json::from_str(text).ok()?;
                if !view.borrowed() {
                    return None;
                }
                Some(Fields::Tool {
                    session: Span::of(text, &view.data.session_id)?,
                    message: Span::of(text, &view.data.assistant_message_id)?,
                    tool: Span::of(text, &view.data.id)?,
                    delta: Span::of(text, &view.data.delta)?,
                })
            }
            Self::Compaction => {
                let view: SessionCompactionDeltaView = serde_json::from_str(text).ok()?;
                if !view.borrowed() {
                    return None;
                }
                Some(Fields::Compaction {
                    session: Span::of(text, &view.data.session_id)?,
                    text: Span::of(text, &view.data.text)?,
                })
            }
        }
    }
}

/// Byte coordinates of a validated, unescaped JSON string. No reference or pointer outlives the view.
#[derive(Clone, Copy, Debug)]
struct Span {
    start: u32,
    end: u32,
}

impl Span {
    fn of(text: &str, value: &Str<'_>) -> Option<Self> {
        let Cow::Borrowed(value) = &value.0 else { return None };
        if value.is_empty() {
            return Some(Self { start: 0, end: 0 });
        }
        let start = (value.as_ptr() as usize).checked_sub(text.as_ptr() as usize)?;
        let end = start.checked_add(value.len())?;
        // Check the range and UTF-8 boundaries before taking its compact byte coordinates.
        text.get(start..end)?;
        Some(Self { start: u32::try_from(start).ok()?, end: u32::try_from(end).ok()? })
    }

    fn get(self, text: &str) -> Option<Str<'_>> {
        text.get(self.start as usize..self.end as usize).map(|value| Str(Cow::Borrowed(value)))
    }
}

#[derive(Clone, Copy, Debug)]
enum Fields {
    Fragment { session: Span, message: Span, ordinal: i64, delta: Span },
    Tool { session: Span, message: Span, tool: Span, delta: Span },
    Compaction { session: Span, text: Span },
}

impl Fields {
    fn fragment(text: &str, data: &SessionTextDeltaDataView<'_>) -> Option<Self> {
        Some(Self::Fragment {
            session: Span::of(text, &data.session_id)?,
            message: Span::of(text, &data.assistant_message_id)?,
            ordinal: data.ordinal,
            delta: Span::of(text, &data.delta)?,
        })
    }
}

/// Still owns every byte for a delta listener that attached after the reader checked it.
#[derive(Debug)]
pub(crate) struct Checked {
    text: String,
    fields: Fields,
}

impl Checked {
    fn fragment(&self) -> Option<SessionTextDeltaDataView<'_>> {
        let Fields::Fragment { session, message, ordinal, delta } = self.fields else { return None };
        Some(SessionTextDeltaDataView {
            session_id: session.get(&self.text)?,
            assistant_message_id: message.get(&self.text)?,
            ordinal,
            delta: delta.get(&self.text)?,
        })
    }

    fn tool(&self) -> Option<SessionToolInputDeltaDataView<'_>> {
        let Fields::Tool { session, message, tool, delta } = self.fields else { return None };
        Some(SessionToolInputDeltaDataView {
            session_id: session.get(&self.text)?,
            assistant_message_id: message.get(&self.text)?,
            id: tool.get(&self.text)?,
            delta: delta.get(&self.text)?,
        })
    }

    fn compaction(&self) -> Option<SessionCompactionDeltaDataView<'_>> {
        let Fields::Compaction { session, text } = self.fields else { return None };
        Some(SessionCompactionDeltaDataView { session_id: session.get(&self.text)?, text: text.get(&self.text)? })
    }
}

fn checked(payload: &Payload) -> Option<&Checked> {
    match &payload.0 {
        Kind::Hot(_, checked) => Some(checked),
        Kind::Event(_) | Kind::Retained(_) | Kind::Moving => None,
    }
}

}
mod old{use std::{collections::{VecDeque,HashMap},hash::BuildHasher};use opencode_api::generated::*;use opencode_api::events::Event;use crate::{payload::{Payload,Kind},core::Delta,Mail,Remote}; const HELD:usize=65536; const HELD_BYTES:usize=32<<20;#[derive(Default)]
struct Held {
    mail: VecDeque<Mail>,
    events: usize,
    bytes: usize,
}

impl Held {
    /// Whether it takes another batch: under [`HELD`] events and [`HELD_BYTES`].
    fn room(&self) -> bool {
        self.events < HELD && self.bytes < HELD_BYTES
    }

    /// Holds `mail`. A batch joins a held batch before it when the connection status between them is the same, and
    /// each of its deltas merges into its part's delta in the run of deltas the held batch ends with: appends to
    /// different parts commute, and an event between them keeps its place. A delta that came as JSON is decoded here
    /// only when it merges. A status the hold ends with already adds
    /// nothing, and down, up and down again is down once, so a connection that keeps dropping adds nothing either.
    fn push(&mut self, mail: Mail) {
        if matches!(mail, Mail::Online(false)) && self.ends_down_up() {
            self.mail.pop_back();
            return;
        }
        let (tail, batch) = match (self.mail.back_mut(), mail) {
            (Some(Mail::Batch(tail, before)), Mail::Batch(batch, online)) if online.is_none() || online == *before => {
                (tail, batch)
            }
            (Some(Mail::Online(last)), Mail::Online(online)) if *last == online => return,
            (_, mail) => {
                self.events += mail.events();
                self.bytes += mail.bytes();
                self.mail.push_back(mail);
                return;
            }
        };
        for mut payload in batch {
            let bytes = payload.1;
            self.bytes += bytes;
            // Text deltas match by ordinal, as the connection's own merge does: a message has one open text part.
            let merged = match payload.delta() {
                Some(event) => (0..tail.len())
                    .rev()
                    .map_while(|at| tail[at].delta().map(|last| (at, last.merge(event))))
                    .find_map(|(at, merged)| merged.then_some(at)),
                None => None,
            };
            match merged {
                Some(at) => tail[at].1 += bytes,
                None => {
                    tail.push(payload);
                    self.events += 1;
                }
            }
        }
    }

    /// The hold ends with the connection going down, then up.
    fn ends_down_up(&self) -> bool {
        let mut tail = self.mail.iter().rev();
        matches!((tail.next(), tail.next()), (Some(Mail::Online(true)), Some(Mail::Online(false))))
    }

    /// Sends what fits in the mailbox now; false once the store is gone.
    fn send(&mut self, remote: &Remote) -> bool {
        while let Some(mail) = self.mail.pop_front() {
            let (events, bytes) = (mail.events(), mail.bytes());
            match remote.try_send(mail) {
                Ok(()) => (self.events, self.bytes) = (self.events - events, self.bytes - bytes),
                Err(Some(mail)) => {
                    self.mail.push_front(mail);
                    return true;
                }
                Err(None) => return false,
            }
        }
        true
    }
}
pub fn run(batches:Vec<Mail>)->String{let mut h=Held::default();for batch in batches{h.push(batch)}format!("{:?}|{}|{}|{}",h.mail,h.events,h.bytes,h.room())}
pub fn time(batches:Vec<Mail>)->usize{let mut h=Held::default();for batch in batches{h.push(batch)}std::hint::black_box(h.bytes + h.events + h.mail.len())}
}
mod new{use std::{collections::{VecDeque,HashMap},hash::BuildHasher};use opencode_api::generated::*;use opencode_api::events::Event;use crate::{payload::{Payload,Kind},core::Delta,Mail,Remote}; const HELD:usize=65536; const HELD_BYTES:usize=32<<20;#[derive(Default)]
struct Held {
    mail: VecDeque<Mail>,
    events: usize,
    bytes: usize,
    // Only present for the current last batch, after the original search has fully
    // decoded its trailing delta run. No unseen Hot payload is skipped.
    tail_index: Option<TailIndex>,
}

/// Addresses of the latest possible merge target in one already-decoded suffix.
/// A hash match is only a hint: the event's normal merge checks the actual identity.
/// A collision with another address falls back to the original reverse search.
#[derive(Default)]
struct TailIndex {
    latest: HashMap<u64, usize>,
}

impl TailIndex {
    fn key(&self, delta: Delta<'_>) -> Option<u64> {
        let hash = self.latest.hasher();
        match delta {
            Delta::Fragment { session, message, part, .. } => Some(hash.hash_one((0u8, session, message, part))),
            Delta::ToolInput { session, message, tool, .. } => Some(hash.hash_one((1u8, session, message, tool))),
            Delta::Compaction { .. } => None,
        }
    }

    fn remember(&mut self, event: &V2Event, at: usize) {
        if let Some(key) = Delta::of(event).and_then(|delta| self.key(delta)) {
            self.latest.insert(key, at);
        }
    }

    fn from_decoded(tail: &[Payload], searched: usize) -> Option<Self> {
        let mut index = Self::default();
        let start = tail.len().checked_sub(searched)?;
        for (at, payload) in tail.iter().enumerate().skip(start) {
            let Kind::Event(event) = &payload.0 else { return None };
            if Delta::of(event).is_none() {
                return None;
            }
            index.remember(event, at);
        }
        Some(index)
    }
}

/// Avoid allocating an index for ordinary short runs. A failed linear search of
/// at least this many deltas proves the whole trailing run already decoded.
const INDEX_AFTER: usize = 64;

fn merge_tail(tail: &mut [Payload], event: &V2Event, searched: &mut usize) -> Option<usize> {
    for (at, payload) in tail.iter_mut().enumerate().rev() {
        let Some(last) = payload.delta() else { break };
        *searched += 1;
        if last.merge(event) {
            return Some(at);
        }
    }
    None
}

impl Held {
    /// Whether it takes another batch: under [`HELD`] events and [`HELD_BYTES`].
    fn room(&self) -> bool {
        self.events < HELD && self.bytes < HELD_BYTES
    }

    /// Holds `mail`. A batch joins a held batch before it when the connection status between them is the same, and
    /// each of its deltas merges into its part's delta in the run of deltas the held batch ends with: appends to
    /// different parts commute, and an event between them keeps its place. A delta that came as JSON is decoded here
    /// only when it merges. A status the hold ends with already adds
    /// nothing, and down, up and down again is down once, so a connection that keeps dropping adds nothing either.
    fn push(&mut self, mail: Mail) {
        if matches!(mail, Mail::Online(false)) && self.ends_down_up() {
            self.mail.pop_back();
            return;
        }
        let (tail, batch) = match (self.mail.back_mut(), mail) {
            (Some(Mail::Batch(tail, before)), Mail::Batch(batch, online)) if online.is_none() || online == *before => {
                (tail, batch)
            }
            (Some(Mail::Online(last)), Mail::Online(online)) if *last == online => return,
            (_, mail) => {
                self.tail_index = None;
                self.events += mail.events();
                self.bytes += mail.bytes();
                self.mail.push_back(mail);
                return;
            }
        };
        for mut payload in batch {
            let bytes = payload.1;
            self.bytes += bytes;
            // Text deltas match by ordinal, as the connection's own merge does: a message has one open text part.
            let merged = match payload.delta() {
                Some(event) => {
                    let mut searched = 0;
                    let merged = match self.tail_index.as_ref() {
                        Some(index) => match Delta::of(event).and_then(|delta| index.key(delta)) {
                            Some(key) => match index.latest.get(&key).copied() {
                                Some(at) if tail[at].delta().is_some_and(|last| last.merge(event)) => Some(at),
                                // A same-hash different address cannot rule out an earlier match.
                                Some(_) => merge_tail(tail, event, &mut searched),
                                None => None,
                            },
                            // A compaction delta will never merge.
                            None => None,
                        },
                        None => merge_tail(tail, event, &mut searched),
                    };
                    if merged.is_none() {
                        if self.tail_index.is_none() && searched >= INDEX_AFTER {
                            self.tail_index = TailIndex::from_decoded(tail, searched);
                        }
                        if let Some(index) = &mut self.tail_index {
                            index.remember(event, tail.len());
                        }
                    }
                    merged
                }
                None => {
                    self.tail_index = None;
                    None
                }
            };
            match merged {
                Some(at) => tail[at].1 += bytes,
                None => {
                    tail.push(payload);
                    self.events += 1;
                }
            }
        }
    }

    /// The hold ends with the connection going down, then up.
    fn ends_down_up(&self) -> bool {
        let mut tail = self.mail.iter().rev();
        matches!((tail.next(), tail.next()), (Some(Mail::Online(true)), Some(Mail::Online(false))))
    }

    /// Sends what fits in the mailbox now; false once the store is gone.
    fn send(&mut self, remote: &Remote) -> bool {
        while let Some(mail) = self.mail.pop_front() {
            let (events, bytes) = (mail.events(), mail.bytes());
            match remote.try_send(mail) {
                Ok(()) => {
                    (self.events, self.bytes) = (self.events - events, self.bytes - bytes);
                    if self.mail.is_empty() {
                        self.tail_index = None;
                    }
                }
                Err(Some(mail)) => {
                    self.mail.push_front(mail);
                    return true;
                }
                Err(None) => return false,
            }
        }
        true
    }
}
pub fn run(batches:Vec<Mail>)->String{let mut h=Held::default();for batch in batches{h.push(batch)}format!("{:?}|{}|{}|{}",h.mail,h.events,h.bytes,h.room())}
pub fn time(batches:Vec<Mail>)->usize{let mut h=Held::default();for batch in batches{h.push(batch)}std::hint::black_box(h.bytes + h.events + h.mail.len())}
use crate::payload::Wanted;
    #[test]
    fn long_held_runs_keep_nearest_merges_receipts_and_barriers() {
        use serde_json::json;
        let wanted = Wanted::default();
        let tool = |id: usize, delta: &str| Payload::read(json!({
            "id":"evt_tool","created":1,"type":"session.tool.input.delta",
            "durable":{"aggregateID":"ses_one","seq":1,"version":1},
            "data":{"sessionID":"ses_one","assistantMessageID":"msg_one",
                "id":format!("call_{id}"),"delta":delta},
        }).to_string(), &wanted).unwrap();
        let marker = || Payload::read(json!({
            "id":"evt_marker","created":1,"type":"tui.prompt.append",
            "data":{"text":"separator"},
        }).to_string(), &wanted).unwrap();
        let initial: Vec<_> = (0..INDEX_AFTER).map(|i| tool(i,"x")).collect();
        let original_first = initial[0].1;
        let initial_bytes = initial.iter().map(|p| p.1).sum::<usize>();
        let mut held = Held::default();
        held.push(Mail::Batch(initial,Some(true)));
        let miss = tool(INDEX_AFTER,"y");
        let miss_bytes = miss.1;
        held.push(Mail::Batch(vec![miss],Some(true)));
        assert!(held.tail_index.is_some());
        let next = tool(0,"a");
        let next_bytes = next.1;
        // Simulate a same-hash candidate with a different actual address.
        let index = held.tail_index.as_mut().unwrap();
        let mut probe = tool(0, "a");
        let key = index.key(Delta::of(probe.event().unwrap()).unwrap()).unwrap();
        index.latest.insert(key, INDEX_AFTER);
        held.push(Mail::Batch(vec![next], Some(true)));
        assert_eq!(held.events, INDEX_AFTER + 1);
        assert_eq!(held.bytes, initial_bytes + miss_bytes + next_bytes);
        let Some(Mail::Batch(tail,_)) = held.mail.back() else { panic!("missing held batch") };
        let Kind::Event(V2Event::SessionToolInputDelta(first)) = &tail[0].0 else { panic!("first event is not decoded") };
        assert_eq!(first.data.delta,"xa");
        assert_eq!(tail[0].1,original_first + next_bytes);
        let Kind::Event(V2Event::SessionToolInputDelta(last)) = &tail[INDEX_AFTER].0 else {panic!("last event is not decoded")};
        assert_eq!(last.data.delta,"y");
        let separator = marker();
        let more = tool(0,"b");
        let extra_bytes = separator.1 + more.1;
        held.push(Mail::Batch(vec![separator,more], Some(true)));
        assert!(held.tail_index.is_none());
        assert_eq!(held.events, INDEX_AFTER + 3);
        assert_eq!(held.bytes, initial_bytes + miss_bytes + next_bytes + extra_bytes);
        let Some(Mail::Batch(tail,_)) = held.mail.back() else { panic!("missing held batch") };
        let Kind::Event(V2Event::SessionToolInputDelta(last)) = &tail[INDEX_AFTER+2].0 else {panic!("last event is not decoded")};
        assert_eq!(last.data.delta,"b");
        held.push(Mail::Online(false));
        assert!(held.tail_index.is_none());
    }

}
use serde_json::json;
use payload::{Payload,Wanted};
fn make(n:usize,scenario:&str,seed:u64)->Vec<Mail>{
 let mut r=seed; let mut rand=||{r=r.wrapping_mul(6364136223846793005).wrapping_add(1);r>>32};
 let wanted=Wanted::default();
 let mut mail=Vec::new();
 let mut batch=Vec::new();
 for i in 0..n {
  let k=match scenario{"distinct"=>i,"tiny"=>0,"compact"=>i,"mixed"=>(rand()%100) as usize,_=>i%128};
  let kind=match scenario{"compact"=>"session.compaction.delta","mixed"=>match rand()%7{0=>"session.reasoning.delta",1=>"session.compaction.delta",2=>"session.tool.input.delta",3 if i%11==0=>"tui.prompt.append",_=>"session.text.delta"},_=>"session.tool.input.delta"};
  let delta=if scenario=="mixed"&&i%3==0 {"a\nb"}else{"abc"};
  let data=match kind {"session.compaction.delta"=>json!({"sessionID":"ses_é","text":delta}),"tui.prompt.append"=>json!({"text":"boundary"}),"session.tool.input.delta"=>json!({"sessionID":"ses_é","assistantMessageID":"msg_a","id":format!("call_{k}"),"delta":delta}),_=>json!({"sessionID":"ses_é","assistantMessageID":"msg_a","ordinal":k,"delta":delta})};
  let raw=json!({"type":kind,"created":i,"id":format!("evt_{i}"),"data":data,"durable":{"aggregateID":"ses_é","seq":i+1,"version":1}}).to_string();
  batch.push(Payload::read(raw,&wanted).unwrap());
  let width=if scenario=="mixed"{(rand()%7+1) as usize}else{1};
  if batch.len()>=width||i+1==n{
    let status=if scenario=="mixed"&&i%37==0 {Some(false)}else{Some(true)};
    mail.push(Mail::Batch(std::mem::take(&mut batch),status));
    if scenario=="mixed"&&i%103==0 {mail.push(Mail::Online(false));mail.push(Mail::Online(true));if i%2==0{mail.push(Mail::Online(false))}}
  }
 }
 mail
}
fn main(){
 let args:Vec<_>=std::env::args().collect();
 if args.len()==1{
  for seed in 0..100 {for (n,scenario) in [(1000,"mixed"),(500,"distinct"),(800,"round"),(800,"compact"),(100,"tiny")]{assert_eq!(old::run(make(n,scenario,seed)),new::run(make(n,scenario,seed)),"{n} {scenario} {seed}");}}
  println!("500 exact ordered mail/count/receipt/Kind comparisons pass");return
 }
 let n=args[1].parse().unwrap();let scenario=&args[2];let mode=&args[3];let loops=args[4].parse().unwrap();let mut total=0u128;
 let mut c=0;
 for i in 0..loops{let batches=make(n,scenario,i);let start=std::time::Instant::now();c+=if mode=="old"{old::time(batches)}else{new::time(batches)};total+=start.elapsed().as_nanos();}
 println!("{n} {scenario} {mode} {loops} {total} {c}");
}
