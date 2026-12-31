use opencode_api_types::*;
use std::{hash::{DefaultHasher, Hash, Hasher},hint::black_box,time::Instant};
mod grouping { use super::*; #[derive(Clone,Debug,PartialEq)] pub struct Group;
pub(crate) fn parent(tool: &SessionMessageAssistantTool) -> Option<&str> {
    let metadata = match &tool.state {
        SessionMessageAssistantToolState::Running(s) => &s.metadata,
        SessionMessageAssistantToolState::Completed(s) => s.metadata.as_ref()?,
        SessionMessageAssistantToolState::Error(s) => s.metadata.as_ref()?,
        _ => return None,
    };
    metadata.get("proteus")?.get("parentCallId")?.as_str().filter(|id| !id.is_empty())
}
pub(super) fn instruction_path_refs(message: Option<&SessionMessageInfo>) -> impl Iterator<Item = &str> + Clone {
    let metadata = match message {
        Some(SessionMessageInfo::Synthetic(message)) => message.metadata.as_ref(),
        _ => None,
    };
    metadata
        .and_then(|metadata| metadata.get("instruction"))
        .and_then(|instruction| instruction.as_object())
        .and_then(|instruction| instruction.get("paths"))
        .and_then(|paths| paths.as_array())
        .into_iter()
        .flatten()
        .filter_map(serde_json::Value::as_str)
}
}
fn shape(message: &SessionMessageInfo) -> u64 {
    let mut hasher = DefaultHasher::new();
    std::mem::discriminant(message).hash(&mut hasher);
    message.id().hash(&mut hasher);
    fn error(error: &SessionStructuredError) -> (&str, &str) {
        (&error.r#type, &error.message)
    }
    match message {
        SessionMessageInfo::Assistant(assistant) => {
            let terminal = terminal(assistant);
            let check_tools = terminal && assistant.retry.is_none() && assistant.error.is_none();
            let mut unfinished = false;
            let (mut texts, mut reasonings) = (0usize, 0usize);
            for item in &assistant.content {
                match item {
                    SessionMessageAssistantContentItem::Text(text) => {
                        texts += 1;
                        if !blank(&text.text) {
                            (0u8, texts).hash(&mut hasher);
                        }
                    }
                    SessionMessageAssistantContentItem::Reasoning(reasoning) => {
                        reasonings += 1;
                        if !blank(&reasoning.text) {
                            let done = reasoning.time.as_ref().is_some_and(|time| time.completed.is_some());
                            (1u8, reasonings, done).hash(&mut hasher);
                        }
                    }
                    SessionMessageAssistantContentItem::Tool(tool) => {
                        (2u8, &tool.id, &tool.name, grouping::parent(tool)).hash(&mut hasher);
                        unfinished = unfinished || (check_tools && unfinished_tool(&tool.state));
                    }
                    SessionMessageAssistantContentItem::Unknown(_) => {}
                }
            }
            (
                terminal,
                settled_with(assistant, terminal, || unfinished),
                assistant.retry.is_some(),
                assistant.error.as_ref().map(error),
            )
                .hash(&mut hasher);
        }
        SessionMessageInfo::Idle(idle) => {
            (idle.error.as_ref().map(error), idle.outcome == SessionInfoOutcome::Interrupted).hash(&mut hasher);
        }
        SessionMessageInfo::Synthetic(synthetic) => {
            synthetic.description.as_deref().is_none_or(blank).hash(&mut hasher);
            let paths = grouping::instruction_path_refs(Some(message));
            // Keep the slice hash without allocating owned path strings.
            paths.clone().count().hash(&mut hasher);
            for path in paths {
                path.hash(&mut hasher);
            }
        }
        SessionMessageInfo::Compaction(compaction) => {
            std::mem::discriminant(compaction).hash(&mut hasher);
            if let SessionMessageCompaction::Failed(failed) = compaction {
                error(&failed.error).hash(&mut hasher);
            }
        }
        _ => {}
    }
    hasher.finish()
}
fn blank(text: &str) -> bool {
    text.trim_start().is_empty()
}
fn terminal(assistant: &SessionMessageAssistant) -> bool {
    assistant.finish.as_ref().is_some_and(|finish| {
        !matches!(finish, SessionMessageAssistantFinish::ToolCalls | SessionMessageAssistantFinish::Unknown2)
    }) || assistant.error.is_some()
}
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
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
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


fn fixture(n: usize) -> SessionMessageInfo {
 let mut m=SessionMessageAssistant::default();
 m.id=SessionMessageID("msg_live".into());
 for i in 0..n {
   m.content.push(SessionMessageAssistantContentItem::Tool(SessionMessageAssistantTool {
       r#type:tag::Tool,id:format!("call_{i:05}"),name:if i%2==0 {"read_file".into()}else{"exec_command".into()},
       executed:Some(true),native:None,state:SessionMessageAssistantToolState::Completed(SessionMessageToolStateCompleted::default()),
       time:SessionMessageAssistantToolTime::default()
   }));
 }
 m.content.push(SessionMessageAssistantContentItem::Text(SessionMessageAssistantText{r#type:tag::Text,text:"x".repeat(2*1024*1024),..Default::default()}));
 SessionMessageInfo::Assistant(m)
}
mod footer { use super::*; #[derive(Clone,Debug,PartialEq)] pub struct CacheUsage {
    pub read: f64,
    pub model: ModelRef,
}
impl CacheUsage {
    pub fn of(message: &SessionMessageAssistant) -> Self {
        Self { read: message.tokens.as_ref().map_or(0.0, |tokens| tokens.cache.read), model: message.model.clone() }
    }
}
pub fn total(message: &SessionMessageAssistant) -> f64 {
    message
        .tokens
        .as_ref()
        .map_or(0.0, |tokens| tokens.input + tokens.output + tokens.reasoning + tokens.cache.read + tokens.cache.write)
}
}use std::collections::HashSet;
#[derive(Clone,Copy,Debug,PartialEq,Eq,Hash)] pub struct MessageKey(pub u32);
#[derive(Clone,Copy)] struct Messages<'a>{visible:&'a [SessionMessageInfo]}
impl Messages<'_>{fn key_at(&self,position:usize)->MessageKey{MessageKey(position as u32)}}
#[derive(Clone,Debug,PartialEq)]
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
struct Model { projected_at: Option<u64> }
impl Model {
fn promote_append_projection(&mut self, revision: Option<u64>) {
        if let (Some(projected), Some(revision)) = (self.projected_at, revision)
            && projected.checked_add(1) == Some(revision)
        {
            self.projected_at = Some(revision);
        }
    }
}

type Projection = ((Vec<Spec>,bool),Vec<u64>);
#[inline(never)]
fn project(m:&[SessionMessageInfo]) -> Projection {
 let rows=project_window(Messages{visible:m},false,false,&HashSet::new());
 let shapes=m.iter().map(shape).collect::<Vec<_>>();
 (rows,shapes)
}

fn main(){
 let a:Vec<_>=std::env::args().collect();
 let prior:usize=a[1].parse().unwrap(); let n:usize=a[2].parse().unwrap();
 let mode=&a[3];let hint=a[4]=="yes";let stride:u64=a[5].parse().unwrap();let loops:usize=a[6].parse().unwrap();
 let mut msgs=(0..prior).map(|i|{
 if i%2==0 {serde_json::from_value::<SessionMessageInfo>(serde_json::json!({"id":format!("msg_{i}"),"type":"user","text":"previous prompt","time":{"created":i}})).unwrap()}
 else {serde_json::from_value::<SessionMessageInfo>(serde_json::json!({"id":format!("msg_{i}"),"type":"assistant","agent":"proteus","model":{"providerID":"p","id":"m"},"time":{"created":i,"completed":i+1},"finish":"stop","content":[{"type":"text","text":"previous answer"}]})).unwrap()}
 }).collect::<Vec<_>>();
 msgs.push(fixture(n));
 let mut current=SessionInfo::default();
 let mut cached=project(&msgs);
 let mut model=Model{projected_at:Some(0)};
 let mut rebuilt=0usize;let mut checksum=0usize;
 let start=Instant::now();
 for i in 1..=loops{
   // actual current usage producer changes cost/tokens, never transcript.
   current.cost=i as f64;
   current.tokens.input=i as f64;
   black_box(&current);
   let rev=i as u64*stride;
   if mode=="new" && black_box(hint) {model.promote_append_projection(Some(rev));}
   if mode=="old" || model.projected_at!=Some(rev) {
      cached=project(black_box(&msgs));
      model.projected_at=Some(rev);rebuilt+=1;
   }
   checksum=checksum.wrapping_add(black_box(cached.0.0.len())+black_box(cached.1.len()));
 }
 let elapsed=start.elapsed().as_nanos();
 assert_eq!(cached,project(&msgs));
 println!("{prior} {n} {mode} {hint} {stride} {loops} {elapsed} {rebuilt} {checksum}");
}
