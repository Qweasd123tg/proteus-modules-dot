mod old {
//! The events as the connection hands them to the store. The connection decodes each event, as the stream's reader
//! did, except the streaming deltas, which nothing keeps: a delta that no listener wants, and whose strings have no
//! escape, it only checks, through a view that borrows its strings. The store decodes that view again where it applies
//! it, which allocates nothing.

use std::borrow::Cow;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use opencode_api::de::Raw;
use opencode_api::events::Event;
use opencode_api::generated::*;
use opencode_api::sse;
use serde::Deserialize;


/// An event as the store's connection hands it over: decoded, or the JSON of a delta that the connection checked; and
/// the bytes of JSON it was read from, none for an event made in process.
#[derive(Debug)]
pub struct Payload(pub(crate) Kind, pub(crate) usize);

// The event unboxed, as the connection's batches held events before: a box would cost an allocation per event.
#[allow(clippy::large_enum_variant)]
#[derive(Debug)]
pub(crate) enum Kind {
    Hot(Hot, String),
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
    /// not decode. A delta, when `wanted` does not want the deltas and its strings have no escape, is only checked,
    /// through the view that borrows its strings.
    pub fn read(text: String, wanted: &Wanted) -> Result<Self, sse::Error> {
        let hot = Hot::of(&text);
        if let Some(hot) = hot
            && !wanted.deltas()
            && hot.borrows(&text)
        {
            let bytes = text.len();
            return Ok(Self(Kind::Hot(hot, text), bytes));
        }
        decode(&text, hot).map(|event| Self(Kind::Event(event), text.len()))
    }

    /// The event, decoded in place if it is JSON; `None` for JSON that does not decode, which [`Payload::read`] did
    /// not let through.
    pub(crate) fn event(&mut self) -> Option<&mut V2Event> {
        if let Kind::Hot(hot, text) = &self.0 {
            self.0 = Kind::Event(decode(text, Some(*hot)).ok()?);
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

    /// Whether `text` decodes as its view, which accepts nothing its owned event rejects, with every string borrowed.
    fn borrows(self, text: &str) -> bool {
        match self {
            Self::Text => serde_json::from_str(text).is_ok_and(|view: SessionTextDeltaView| view.borrowed()),
            Self::Reasoning => serde_json::from_str(text).is_ok_and(|view: SessionReasoningDeltaView| view.borrowed()),
            Self::ToolInput => serde_json::from_str(text).is_ok_and(|view: SessionToolInputDeltaView| view.borrowed()),
            Self::Compaction => {
                serde_json::from_str(text).is_ok_and(|view: SessionCompactionDeltaView| view.borrowed())
            }
        }
    }
}



pub fn run(text:String)->usize{
 let p=Payload::read(text,&Wanted::default()).unwrap();
 match p.0 {
  Kind::Hot(h,json)=>match h{
   Hot::Text|Hot::Reasoning=>{let d=if h==Hot::Text{serde_json::from_str::<SessionTextDeltaView>(&json).unwrap().data}else{serde_json::from_str::<SessionReasoningDeltaView>(&json).unwrap().data};super::fragment_value(d)},
   Hot::ToolInput=>super::tool_value(serde_json::from_str::<SessionToolInputDeltaView>(&json).unwrap().data),
   Hot::Compaction=>super::compact_value(serde_json::from_str::<SessionCompactionDeltaView>(&json).unwrap().data),
  },
  Kind::Event(event)=>super::val_event(event),
  _=>0
 }
}
pub fn size()->usize{std::mem::size_of::<Payload>()}
}
mod new {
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


pub fn run(text:String)->usize{
 let p=Payload::read(text,&Wanted::default()).unwrap();
 match p.0{
  Kind::Hot(h,c)=>match h{
   Hot::Text|Hot::Reasoning=>super::fragment_value(c.fragment().unwrap()),
   Hot::ToolInput=>super::tool_value(c.tool().unwrap()),
   Hot::Compaction=>super::compact_value(c.compaction().unwrap()),
  },
  Kind::Event(event)=>super::val_event(event),
  _=>0
 }
}
pub fn size()->usize{std::mem::size_of::<Payload>()}
}
use opencode_api::generated::*;
use std::{hint::black_box,time::Instant};
fn val(d:&str)->usize{d.len()+d.as_bytes().first().copied().unwrap_or(0) as usize+d.as_bytes().last().copied().unwrap_or(0) as usize}
fn fragment_value(d:SessionTextDeltaDataView<'_>)->usize{val(&d.session_id)+val(&d.assistant_message_id)+d.ordinal as usize+val(&d.delta)}
fn tool_value(d:SessionToolInputDeltaDataView<'_>)->usize{val(&d.session_id)+val(&d.assistant_message_id)+val(&d.id)+val(&d.delta)}
fn compact_value(d:SessionCompactionDeltaDataView<'_>)->usize{val(&d.session_id)+val(&d.text)}
fn val_event(e:V2Event)->usize {
 match e {
   V2Event::SessionTextDelta(e)=>{let d=e.data;val(d.session_id.as_str())+val(d.assistant_message_id.as_str())+d.ordinal as usize+val(&d.delta)},
   V2Event::SessionReasoningDelta(e)=>{let d=e.data;val(d.session_id.as_str())+val(d.assistant_message_id.as_str())+d.ordinal as usize+val(&d.delta)},
   V2Event::SessionToolInputDelta(e)=>{let d=e.data;val(d.session_id.as_str())+val(d.assistant_message_id.as_str())+val(&d.id)+val(&d.delta)},
   V2Event::SessionCompactionDelta(e)=>{let d=e.data;val(d.session_id.as_str())+val(&d.text)},
   _=>0,
 }
}
fn main(){
 let a:Vec<_>=std::env::args().collect();let n:usize=a[1].parse().unwrap();let meta:usize=a[2].parse().unwrap();
 let mode=&a[3];let kind=&a[4];let loops:usize=a[5].parse().unwrap();
 let variant=match kind.as_str(){"tool"=>"session.tool.input.delta","reason"=>"session.reasoning.delta","compact"=>"session.compaction.delta",_=>"session.text.delta"};
 let delta=if kind=="escaped"{char::from(10).to_string().repeat(n)}else{"a".repeat(n)};
 let input=match kind.as_str(){"tool"=>serde_json::json!({"sessionID":"ses_é","assistantMessageID":"msg_α","id":"call_42","delta":delta}),"compact"=>serde_json::json!({"sessionID":"ses_é","text":delta}),_=>serde_json::json!({"sessionID":"ses_é","assistantMessageID":"msg_α","ordinal":2,"delta":delta})};
 let mut m=serde_json::Map::new();for i in 0..meta{m.insert(format!("key{i}"),serde_json::json!({"nested":["foo","bar",7]}));}
 let text=serde_json::json!({"id":"evt","type":variant,"created":1,"metadata":m,"data":input}).to_string();
 let expected=old::run(text.clone());assert_eq!(expected,new::run(text.clone()));
 let f=if mode=="old"{old::run}else{new::run};let f=black_box(f);
 let now=Instant::now();let mut c=0usize;
 for _ in 0..loops{c=c.wrapping_add(black_box(f(black_box(text.clone()))))}
 println!("{n} {meta} {mode} {kind} {loops} {} {c}",now.elapsed().as_nanos());
 eprintln!("payload size old={} new={}",old::size(),new::size());
}
