#![allow(dead_code)]
use opencode_api::generated::*;
use opencode_store::{MessageKey,State};
use opencode_local::cli_config::{Info,Grouping,Verbosity};
use serde_json::json;
use std::{collections::{HashSet,HashMap},cell::{Cell,RefCell},rc::Rc,time::Duration};
mod grouping {
use super::*;
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Kind {
    Activity,
    Reasoning,
    Exploration,
    Instructions,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Node {
    Entry(Spec),
    Group(Group),
}

#[derive(Clone, Debug, PartialEq)]
pub struct Group {
    pub kind: Kind,
    pub children: Vec<Node>,
    pub size: usize,
    pub completed: bool,
    /// The tool rows below that wait on a permission request, which show outside the group ([`partition_pending`]).
    pub pending: Vec<Spec>,
}

}
mod footer{use super::*;#[derive(Clone, Debug, PartialEq)]
pub struct CacheUsage {
    pub read: f64,
    pub model: ModelRef,
}

impl CacheUsage {
    pub fn of(message: &SessionMessageAssistant) -> Self {
        Self { read: message.tokens.as_ref().map_or(0.0, |tokens| tokens.cache.read), model: message.model.clone() }
    }
}pub fn total(message: &SessionMessageAssistant) -> f64 {
    message
        .tokens
        .as_ref()
        .map_or(0.0, |tokens| tokens.input + tokens.output + tokens.reasoning + tokens.cache.read + tokens.cache.write)
}}
#[derive(Clone, Default)]
pub struct Toggles(Rc<RefCell<HashSet<String>>>);

impl Toggles {
    pub(crate) fn details(&self, message: &str, tool: &str) -> Switch {
        let state = self.switch();
        state.key(format!("details {message} {tool}"));
        state
    }

    /// A closed switch, until it has a key the reader opened.
    pub fn switch(&self) -> Switch {
        Switch { toggles: self.clone(), key: RefCell::default() }
    }
}

/// One widget's open state in [`Toggles`].
pub struct Switch {
    toggles: Toggles,
    key: RefCell<String>,
}

impl Switch {
    /// Names what the widget shows, once it knows: a tool call's ID, a message's, with what it opens.
    pub fn key(&self, key: String) {
        if *self.key.borrow() != key {
            *self.key.borrow_mut() = key;
        }
    }

    pub fn get(&self) -> bool {
        let key = self.key.borrow();
        !key.is_empty() && self.toggles.0.borrow().contains(key.as_str())
    }

    /// Opens a closed switch or closes an open one, and returns whether it is open. A switch without a key stays shut.
    pub fn flip(&self) -> bool {
        let key = self.key.borrow();
        if key.is_empty() {
            return false;
        }
        let mut open = self.toggles.0.borrow_mut();
        if open.remove(key.as_str()) {
            return false;
        }
        open.insert(key.clone());
        true
    }
}

struct Visible<'a> {
    session: &'a SessionID,
    info: Option<&'a SessionInfo>,
    /// The suffix from the exact revert boundary, if it is loaded. An ID fallback does not locate that boundary.
    reverted: Option<&'a [SessionMessageInfo]>,
    /// Visible messages before the revert boundary.
    lookup: Messages<'a>,
}

impl<'a> Visible<'a> {
    fn of(state: &'a State, session: &'a SessionID) -> Self {
        let transcript = state.transcript(session);
        let all = transcript.map(opencode_store::Transcript::items).unwrap_or_default();
        let info = state.session(session);
        let boundary = info.and_then(|info| info.revert.as_ref()).map(|revert| revert.message_id.as_str());
        let (messages, reverted) =
            revert_window(all, boundary, |id| transcript.and_then(|transcript| transcript.first_id_position(id)));
        let lookup = Messages { transcript, visible: messages };
        Self { session, info, reverted, lookup }
    }
}

fn revert_window<'a>(
    all: &'a [SessionMessageInfo],
    boundary: Option<&str>,
    locate: impl FnOnce(&str) -> Option<usize>,
) -> (&'a [SessionMessageInfo], Option<&'a [SessionMessageInfo]>) {
    let Some(boundary) = boundary else { return (all, None) };
    // IDs don't follow transcript order; only an unloaded boundary falls back to comparing them.
    if let Some(position) = locate(boundary) {
        let (visible, reverted) = all.split_at(position);
        return (visible, Some(reverted));
    }
    let end = all.iter().position(|message| message.id() >= boundary).unwrap_or(all.len());
    (&all[..end], None)
}

/// The visible messages, found by key.
#[derive(Clone, Copy)]
pub struct Messages<'a> {
    /// `None` for messages outside the store, whose keys are their positions.
    transcript: Option<&'a opencode_store::Transcript>,
    pub visible: &'a [SessionMessageInfo],
}

impl<'a> Messages<'a> {
    /// Messages outside the store, keyed by their positions.
    pub fn of(visible: &'a [SessionMessageInfo]) -> Self {
        Self { transcript: None, visible }
    }

    pub fn key_at(&self, position: usize) -> MessageKey {
        self.transcript.map_or(MessageKey(position as u32), |transcript| transcript.keys()[position])
    }

    /// Where the message of `key` is, while it is visible.
    pub fn position(&self, key: MessageKey) -> Option<usize> {
        let position = match self.transcript {
            Some(transcript) => transcript.position(key)?,
            None => key.0 as usize,
        };
        (position < self.visible.len()).then_some(position)
    }

    pub fn get(&self, key: MessageKey) -> Option<&'a SessionMessageInfo> {
        self.position(key).map(|position| &self.visible[position])
    }

    pub fn assistant(&self, key: MessageKey) -> Option<&'a SessionMessageAssistant> {
        match self.get(key)? {
            SessionMessageInfo::Assistant(assistant) => Some(assistant),
            _ => None,
        }
    }

    /// The key of visible message `id`.
    pub fn key(&self, id: &str) -> Option<MessageKey> {
        let key = match self.transcript {
            Some(transcript) => transcript.key(id)?,
            None => MessageKey(self.visible.iter().position(|message| message.id() == id)? as u32),
        };
        self.position(key).map(|_| key)
    }
}

fn blank(text: &str) -> bool {
    text.trim_start().is_empty()
}

fn terminal(assistant: &SessionMessageAssistant) -> bool {
    assistant.finish.as_ref().is_some_and(|finish| {
        !matches!(finish, SessionMessageAssistantFinish::ToolCalls | SessionMessageAssistantFinish::Unknown2)
    }) || assistant.error.is_some()
}

/// A saved fragment can already say `stop` while a tool is awaiting approval
/// and the session's running status has not arrived yet.
fn settled(assistant: &SessionMessageAssistant) -> bool {
    settled_with(assistant, terminal(assistant), || {
        assistant.content.iter().any(|part| {
            let SessionMessageAssistantContentItem::Tool(tool) = part else { return false };
            unfinished_tool(&tool.state)
        })
    })
}

fn unfinished_tool(state: &SessionMessageAssistantToolState) -> bool {
    matches!(state, SessionMessageAssistantToolState::Streaming(_) | SessionMessageAssistantToolState::Running(_))
}

fn settled_with(assistant: &SessionMessageAssistant, terminal: bool, unfinished: impl FnOnce() -> bool) -> bool {
    terminal && assistant.retry.is_none() && (assistant.error.is_some() || !unfinished())
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Part {
    Text(usize),
    Reasoning(usize),
    Tool(usize),
}

impl Part {
    pub fn resolve<'a>(&self, message: &'a SessionMessageAssistant) -> Option<&'a SessionMessageAssistantContentItem> {
        self.resolve_indexed(message).map(|(_, item)| item)
    }

    fn resolve_indexed<'a>(
        &self,
        message: &'a SessionMessageAssistant,
    ) -> Option<(usize, &'a SessionMessageAssistantContentItem)> {
        let (want_text, ordinal) = match self {
            Self::Tool(index) => {
                return message
                    .content
                    .get(*index)
                    .filter(|item| matches!(item, SessionMessageAssistantContentItem::Tool(_)))
                    .map(|item| (*index, item));
            }
            Self::Text(ordinal) => (true, *ordinal),
            Self::Reasoning(ordinal) => (false, *ordinal),
        };
        message
            .content
            .iter()
            .enumerate()
            .filter(|(_, item)| match item {
                SessionMessageAssistantContentItem::Text(_) => want_text,
                SessionMessageAssistantContentItem::Reasoning(_) => !want_text,
                _ => false,
            })
            .nth(ordinal)
    }
}

#[derive(Clone, Debug, PartialEq)]
pub enum Spec {
    Message(MessageKey),
    Part {
        message: MessageKey,
        part: Part,
    },
    Footer(MessageKey),
    TurnUsage {
        messages: Vec<MessageKey>,
        previous: Option<footer::CacheUsage>,
    },
    Group(grouping::Group),
    /// A compaction waiting in the inbox, by inbox ID.
    CompactionQueued(String),
}

#[derive(Default)]
struct TurnRows<'a> {
    tail: Option<(&'a SessionMessageAssistant, MessageKey)>,
    last_used: Option<&'a SessionMessageAssistant>,
    usage: Vec<MessageKey>,
    previous: Option<footer::CacheUsage>,
}

impl<'a> TurnRows<'a> {
    fn step(&mut self, assistant: &'a SessionMessageAssistant, key: MessageKey, turn_tokens: bool) {
        self.tail = Some((assistant, key));
        if turn_tokens && footer::total(assistant) > 0.0 {
            self.last_used = Some(assistant);
            self.usage.push(key);
        }
    }

    fn finished(&self) -> bool {
        self.tail.is_some_and(|(assistant, _)| settled(assistant))
    }

    fn flush(&mut self, rows: &mut Vec<Spec>) {
        let Some((_, key)) = self.tail.take() else { return };
        rows.push(Spec::Footer(key));
        if let Some(last) = self.last_used.take() {
            rows.push(Spec::TurnUsage { messages: std::mem::take(&mut self.usage), previous: self.previous.clone() });
            self.previous = Some(footer::CacheUsage::of(last));
        }
    }
}

/// Proteus history can mark every saved fragment (including a tool) as `stop`.
/// Render its content immediately, but defer the metadata until the turn ends.
fn reduce_window(
    messages: Messages<'_>,
    turn_tokens: bool,
    complete_tail: bool,
    queued: &HashSet<MessageKey>,
) -> Vec<Spec> {
    project_window(messages, turn_tokens, complete_tail, queued).0
}

fn project_window(
    messages: Messages<'_>,
    turn_tokens: bool,
    complete_tail: bool,
    queued: &HashSet<MessageKey>,
) -> (Vec<Spec>, bool) {
    let mut legacy = true;
    let mut rows = Vec::new();
    let mut running = Vec::new();
    let mut turn = TurnRows::default();
    // An execution failure that repeats the error of the turn's last step or compaction is
    // already on screen.
    let mut shown_error: Option<(&str, &str)> = None;
    for (position, message) in messages.visible.iter().enumerate() {
        legacy = legacy && !matches!(message, SessionMessageInfo::Idle(_));
        let key = messages.key_at(position);
        if queued.contains(&key) {
            continue;
        }
        let assistant = match message {
            SessionMessageInfo::Assistant(assistant) => assistant,
            SessionMessageInfo::Idle(idle) => {
                if let Some(error) = &idle.error
                    && shown_error != Some((error.r#type.as_str(), error.message.as_str()))
                {
                    rows.push(Spec::Message(key));
                }
                shown_error = None;
                if turn.tail.is_none() && idle.outcome == SessionInfoOutcome::Interrupted {
                    rows.push(Spec::Footer(key));
                }
                turn.flush(&mut rows);
                continue;
            }
            SessionMessageInfo::Synthetic(synthetic) if synthetic.description.as_deref().is_none_or(blank) => {
                continue;
            }
            SessionMessageInfo::Compaction(compaction) => {
                match compaction {
                    SessionMessageCompaction::Failed(failed) => {
                        shown_error = Some((failed.error.r#type.as_str(), failed.error.message.as_str()))
                    }
                    SessionMessageCompaction::Completed(_) => {
                        shown_error = None;
                        turn.previous = None;
                    }
                    SessionMessageCompaction::Running(_) => {
                        running.push(key);
                        continue;
                    }
                    _ => {}
                }
                rows.push(Spec::Message(key));
                continue;
            }
            SessionMessageInfo::Unknown(_) => continue,
            _ => {
                // Legacy transcripts lack idle markers. An input after a terminal
                // answer closes it, whereas steering an unfinished step does not.
                if matches!(message, SessionMessageInfo::User(_) | SessionMessageInfo::Synthetic(_)) && turn.finished()
                {
                    turn.flush(&mut rows);
                    shown_error = None;
                }
                rows.push(Spec::Message(key));
                continue;
            }
        };
        turn.step(assistant, key, turn_tokens);
        shown_error = assistant.error.as_ref().map(|error| (error.r#type.as_str(), error.message.as_str()));
        let (mut texts, mut reasonings) = (0, 0);
        for (index, item) in assistant.content.iter().enumerate() {
            let part = match item {
                SessionMessageAssistantContentItem::Text(text) => {
                    texts += 1;
                    if blank(&text.text) {
                        continue;
                    }
                    Part::Text(texts - 1)
                }
                SessionMessageAssistantContentItem::Reasoning(reasoning) => {
                    reasonings += 1;
                    if blank(&reasoning.text) {
                        continue;
                    }
                    Part::Reasoning(reasonings - 1)
                }
                SessionMessageAssistantContentItem::Tool(_) => Part::Tool(index),
                SessionMessageAssistantContentItem::Unknown(_) => continue,
            };
            rows.push(Spec::Part { message: key, part });
        }
        // Keep failures and retry controls next to their step, including steps
        // that will be followed by a successful response.
        if assistant.retry.is_some()
            || assistant.error.as_ref().is_some_and(|error| error.message != "Step interrupted")
        {
            rows.push(Spec::Message(key));
        }
    }
    // Wait for other messages, but keep the running rows before the final turn footer.
    rows.extend(running.into_iter().map(Spec::Message));
    // An older detached page can end in the middle of a turn. The store
    // reprojects it once we load the following page.
    if complete_tail && turn.finished() {
        turn.flush(&mut rows);
    }
    (rows, legacy)
}

fn tool<'a>(index: Messages<'a>, message: MessageKey, part: &Part) -> Option<&'a SessionMessageAssistantTool> {
    match part.resolve(index.assistant(message)?)? {
        SessionMessageAssistantContentItem::Tool(tool) => Some(tool),
        _ => None,
    }
}

pub const DEFAULT_VERBOSITY: Verbosity = Verbosity::Low;

pub struct Settings {
    pub grouping: Cell<bool>,
    pub verbosity: Cell<Verbosity>,
    pub expanded: RefCell<HashMap<String, bool>>,
    depths: RefCell<HashMap<(MessageKey, Part), u16>>,
}

impl Settings {
    pub fn new(info: &Info) -> Rc<Self> {
        let settings = Rc::new(Self {
            grouping: Cell::new(true),
            verbosity: Cell::new(DEFAULT_VERBOSITY),
            expanded: RefCell::default(),
            depths: RefCell::default(),
        });
        settings.read(info);
        settings
    }

    pub fn read(&self, info: &Info) -> bool {
        let session = info.session.as_ref();
        let grouping = session.and_then(|session| session.grouping) != Some(Grouping::None);
        let verbosity = session.and_then(|session| session.verbosity).unwrap_or(DEFAULT_VERBOSITY);
        let grouping = self.grouping.replace(grouping) != grouping;
        let verbosity = self.verbosity.replace(verbosity) != verbosity;
        grouping || verbosity
    }

}
pub(crate) fn parent(tool: &SessionMessageAssistantTool) -> Option<&str> {
    let metadata = match &tool.state {
        SessionMessageAssistantToolState::Running(s) => &s.metadata,
        SessionMessageAssistantToolState::Completed(s) => s.metadata.as_ref()?,
        SessionMessageAssistantToolState::Error(s) => s.metadata.as_ref()?,
        _ => return None,
    };
    metadata.get("proteus")?.get("parentCallId")?.as_str().filter(|id| !id.is_empty())
}

const CALL_SPAN: usize = 512;
const CALL_LIMIT: usize = 2 * CALL_SPAN;

#[derive(Clone, Copy)]
struct Branch {
    position: usize,
    depth: u16,
    folded: bool,
}

// After this position these calls cannot be the parent of any later row.
#[cold]
fn discard_expired(calls: &mut HashMap<&str, Branch>, position: usize) {
    calls.retain(|_, branch| position - branch.position <= CALL_SPAN);
}

impl Settings {
    /// The walk is linear in the projected page and precedes virtualization.
    /// A child that arrived without its parent still appears. Never hide a
    /// request waiting for a decision, even under a collapsed ancestor.
    pub(crate) fn nest(&self, rows: &mut Vec<Spec>, lookup: Messages<'_>, toggles: &Toggles, blocked: &HashSet<&str>) {
        // Preserve the short, non-pruning path.
        if rows.len() <= CALL_LIMIT {
            self.nest_rows::<false>(rows, lookup, toggles, blocked, 0);
            return;
        }
        // Without a parent reference, no row can be folded or acquire a depth.
        // Earlier independent calls matter only within the first child's horizon.
        let Some(first_child) = rows.iter().position(|spec| {
            matches!(spec, Spec::Part { message, part: part @ Part::Tool(_) }
                if tool(lookup, *message, part).and_then(parent).is_some())
        }) else {
            self.depths.borrow_mut().clear();
            return;
        };
        let skip = first_child.saturating_sub(CALL_SPAN);
        self.nest_rows::<true>(rows, lookup, toggles, blocked, skip);
    }

    fn nest_rows<const PRUNE: bool>(
        &self,
        rows: &mut Vec<Spec>,
        lookup: Messages<'_>,
        toggles: &Toggles,
        blocked: &HashSet<&str>,
        skip: usize,
    ) {
        let mut depths = self.depths.borrow_mut();
        depths.clear();
        let mut calls = HashMap::<&str, Branch>::new();
        let mut position = 0;
        rows.retain(|spec| {
            position += 1;
            if PRUNE && position <= skip {
                return true;
            }
            if let Spec::Message(key) = spec
                && matches!(lookup.get(*key), Some(SessionMessageInfo::User(_)))
            {
                calls.clear();
            }
            let Spec::Part { message, part: part @ Part::Tool(_) } = spec else { return true };
            let Some(tool) = tool(lookup, *message, part) else { return true };
            // There is at most one insertion per row. A full index can retain at most one horizon after
            // dropping older calls, so another sweep takes at least a horizon of new IDs.
            if PRUNE && calls.len() >= CALL_LIMIT {
                discard_expired(&mut calls, position);
            }
            let id = parent(tool);
            let caller = id.and_then(|id| calls.get(id)).filter(|p| position - p.position <= CALL_SPAN);
            let depth = caller.map_or(u16::from(id.is_some()), |p| (p.depth + 1).min(4));
            let hidden = caller.is_some_and(|p| p.folded);
            let folded = hidden
                || (tool.name == "code_mode"
                    && !lookup.assistant(*message).is_some_and(|msg| toggles.details(&msg.id.0, &tool.id).get()));
            calls.insert(&tool.id, Branch { position, depth, folded });
            if hidden && !blocked.contains(tool.id.as_str()) {
                return false;
            }
            if depth > 0 {
                depths.insert((*message, *part), depth);
            }
            true
        });
    }

    pub(crate) fn depth(&self, message: MessageKey, part: Part) -> u16 {
        self.depths.borrow().get(&(message, part)).copied().unwrap_or_default()
    }
}

impl Settings {
    /// The walk is linear in the projected page and precedes virtualization.
    /// A child that arrived without its parent still appears. Never hide a
    /// request waiting for a decision, even under a collapsed ancestor.
    fn native_ab_old_nest(&self, rows: &mut Vec<Spec>, lookup: Messages<'_>, toggles: &Toggles, blocked: &HashSet<&str>) {
        // Short projections cannot fill the bounded index. Keep the lookup loop unchanged for those pages.
        if rows.len() <= CALL_LIMIT {
            self.native_ab_old_nest_rows::<false>(rows, lookup, toggles, blocked);
        } else {
            self.native_ab_old_nest_rows::<true>(rows, lookup, toggles, blocked);
        }
    }

    fn native_ab_old_nest_rows<const PRUNE: bool>(
        &self,
        rows: &mut Vec<Spec>,
        lookup: Messages<'_>,
        toggles: &Toggles,
        blocked: &HashSet<&str>,
    ) {
        let mut depths = self.depths.borrow_mut();
        depths.clear();
        let mut calls = HashMap::<&str, Branch>::new();
        let mut position = 0;
        rows.retain(|spec| {
            position += 1;
            if let Spec::Message(key) = spec
                && matches!(lookup.get(*key), Some(SessionMessageInfo::User(_)))
            {
                calls.clear();
            }
            let Spec::Part { message, part: part @ Part::Tool(_) } = spec else { return true };
            let Some(tool) = tool(lookup, *message, part) else { return true };
            // There is at most one insertion per row. A full index can retain at most one horizon after
            // dropping older calls, so another sweep takes at least a horizon of new IDs.
            if PRUNE && calls.len() >= CALL_LIMIT {
                discard_expired(&mut calls, position);
            }
            let id = parent(tool);
            let caller = id.and_then(|id| calls.get(id)).filter(|p| position - p.position <= CALL_SPAN);
            let depth = caller.map_or(u16::from(id.is_some()), |p| (p.depth + 1).min(4));
            let hidden = caller.is_some_and(|p| p.folded);
            let folded = hidden
                || (tool.name == "code_mode"
                    && !lookup.assistant(*message).is_some_and(|msg| toggles.details(&msg.id.0, &tool.id).get()));
            calls.insert(&tool.id, Branch { position, depth, folded });
            if hidden && !blocked.contains(tool.id.as_str()) {
                return false;
            }
            if depth > 0 {
                depths.insert((*message, *part), depth);
            }
            true
        });
    }

}

pub(crate) fn native_branch_ab(
    label: &str,
    input: &[Spec],
    lookup: Messages<'_>,
    blocked: &HashSet<&str>,
) {
    use std::hint::black_box;
    use std::time::Instant;
    fn cpu() -> u64 {
        std::fs::read_to_string("/proc/thread-self/schedstat")
            .unwrap().split_whitespace().next().unwrap().parse().unwrap()
    }
    let old = Settings::new(&Info::default());
    let new = Settings::new(&Info::default());
    let toggles = Toggles::default();
    let (mut expected, mut actual) = (input.to_vec(), input.to_vec());
    old.native_ab_old_nest(&mut expected, lookup, &toggles, blocked);
    new.nest(&mut actual, lookup, &toggles, blocked);
    assert_eq!(actual, expected, "{label}: rows");
    assert_eq!(*new.depths.borrow(), *old.depths.borrow(), "{label}: depths");
    let original = input.to_vec();
    let mut work = original.clone();
    let mut sample = |candidate: bool, count: usize| {
        let wall = Instant::now();
        let before = cpu();
        for _ in 0..count {
            work.clone_from(&original);
            if candidate {
                new.nest(&mut work, lookup, &toggles, blocked);
            } else {
                old.native_ab_old_nest(&mut work, lookup, &toggles, blocked);
            }
            black_box(&work);
        }
        let elapsed = cpu().saturating_sub(before);
        let wall = wall.elapsed().as_nanos() as u64;
        (elapsed, wall)
    };
    // Actual fixture and allocations already warm; target ~120ms CPU per measurement.
    let (cal, _) = sample(false, 64);
    let _ = sample(true, 64);
    let iters = (120_000_000u64.saturating_mul(64) / cal.max(1)).clamp(16, 500_000) as usize;
    let orders = [
        ["A", "B", "A2"], ["B", "A2", "A"], ["A2", "A", "B"],
        ["A", "A2", "B"], ["B", "A", "A2"], ["A2", "B", "A"],
    ];
    println!("BRANCH_FIXTURE {label} rows={} kept={} iters={iters}", input.len(), expected.len());
    for i in 0..9 {
        for mode in orders[i % orders.len()] {
            let (cpu, wall) = sample(mode == "B", iters);
            println!("BRANCH_AB {label} {i} {mode} cpu={:.3} wall={:.3}",
                cpu as f64 / iters as f64, wall as f64 / iters as f64);
        }
    }
    // Parity remains after the repeated warm calls.
    let (mut a, mut b) = (input.to_vec(), input.to_vec());
    old.native_ab_old_nest(&mut a, lookup, &toggles, blocked);
    new.nest(&mut b, lookup, &toggles, blocked);
    assert_eq!(a, b);
    assert_eq!(*old.depths.borrow(), *new.depths.borrow());
}
    fn assistant(id: &str, content: serde_json::Value, finish: Option<&str>) -> serde_json::Value {
        let mut message = json!({
            "id": id, "type": "assistant", "agent": "build",
            "model": { "providerID": "p", "id": "m" }, "time": { "created": 1 }, "content": content,
        });
        if let Some(finish) = finish {
            message["finish"] = json!(finish);
            message["tokens"] = json!({ "input": 1, "output": 1, "reasoning": 0, "cache": { "read": 0, "write": 0 } });
        }
        message
    }


    fn main() {
        use opencode_api::client::Client;
        use opencode_api::memory::{Memory, Route as MemoryRoute};
        use opencode_store::{Data, Options};
        use std::sync::Arc;
        use std::time::Instant;

        // Manual local adapter, no mounted TUI or network. The actual Store HTTP
        // decode/publication builds stable physical keys; project_window below is
        // the same consumer used by Model::plan, not a positional mock.
        let runtime = tokio::runtime::Builder::new_multi_thread()
            .worker_threads(1).enable_all().build().unwrap();
        for (label, turns, tools, first) in [
            ("plain_3", 1usize, 3usize, None),
            ("nested_3", 1, 3, Some(1usize)),
            ("plain_20", 1, 20, None),
            ("nested_20", 1, 20, Some(1)),
            ("threshold_1024", 1, 1023, None),
            ("threshold_1025", 1, 1024, None),
            ("distributed_1200", 200, 6, None),
            ("wide_4096", 1, 4096, None),
            ("dense_4096", 1, 4096, Some(0)),
            ("mid_4096", 1, 4096, Some(2047)),
            ("late_4096", 1, 4096, Some(4095)),
        ] {
            let session = SessionID(format!("ses_branch_{label}"));
            let mut history = Vec::new();
            for turn in 0..turns {
                history.push(json!({"type":"user","id":format!("msg_user_{turn}"),
                    "text":"fixture","time":{"created":turn * 2 + 1}}));
                let mut content = Vec::new();
                for i in 0..tools {
                    let id = format!("call_{turn}_{i}");
                    let mut state = json!({"status":"completed","input":{},"content":[]});
                    if first.is_some_and(|first| i == first || first == 0) {
                        state["metadata"] = json!({"proteus":{"parentCallId":
                            format!("call_{turn}_{}", i.saturating_sub(1))}});
                    }
                    content.push(json!({"type":"tool","id":id,
                        "name":if first.is_some() && i % 31 == 0 {"code_mode"}else{"read_file"},
                        "state":state,"time":{"created":1,"completed":2}}));
                }
                let mut message = assistant(&format!("msg_assistant_{turn}"), json!(content), None);
                message["time"]["created"] = json!(turn * 2 + 2);
                history.push(message);
            }
            history.reverse();
            let expected = history.len();
            let route = MemoryRoute::json("GET", &format!("/api/session/{session}/message"), 200,
                &json!({"data":history,"cursor":{}}));
            let data = Data::new(
                Client::with_transport("http://localhost:4096", Arc::new(Memory::new(vec![route]))).unwrap(),
                Options { directory: "/work".into(), initial_message_limit: Some(expected as i64), ..Default::default() },
                runtime.handle().clone(),
                || Ok(()),
            );
            data.remember(serde_json::from_value(json!({
                "id":session,"projectID":"project","cost":0,
                "tokens":{"input":0,"output":0,"reasoning":0,"cache":{"read":0,"write":0}},
                "time":{"created":1,"updated":1},"location":{"directory":"/work"},
            })).unwrap());
            let _read = data.message_sync(&session);
            let start = Instant::now();
            loop {
                data.drain();
                if data.read(|state| state.messages_read(&session) && state.messages(&session).len() == expected) {
                    break;
                }
                assert!(start.elapsed() < Duration::from_secs(10), "history did not load: {label}");
                std::thread::sleep(Duration::from_millis(1));
            }
            data.read(|state| {
                let visible = Visible::of(state, &session);
                let lookup = visible.lookup;
                assert!(lookup.transcript.is_some());
                assert_eq!(lookup.visible.len(), expected);
                let (rows, _) = project_window(lookup, false, false, &HashSet::new());
                assert_eq!(rows.len(), turns * (tools + 1), "{label}: projection input");
                native_branch_ab(label, &rows, lookup, &HashSet::new());
            });
        }
    }

