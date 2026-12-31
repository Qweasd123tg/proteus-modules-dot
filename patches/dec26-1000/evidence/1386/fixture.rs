use opencode_api::generated::*;
use opencode_ui::tool_info::{ExecuteStatus,ToolKind,canonical_tool_name,execute_call_refs,tool_metadata};
use serde_json::json;
use std::{collections::HashSet,hint::black_box};
#[derive(Clone, Copy,Debug,PartialEq,Eq,Hash)]struct MessageKey(u32);
mod footer{#[derive(Clone,Debug,PartialEq)]pub struct CacheUsage;}
mod grouping{pub(super) use super::Group;}
#[derive(Clone,Copy,Debug,PartialEq,Eq,Hash)]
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
#[derive(Clone,Copy,Debug,PartialEq,Eq,Hash)]
pub enum Kind {
    Activity,
    Reasoning,
    Exploration,
    Instructions,
}
#[derive(Clone,Debug,PartialEq)]
pub enum Node {
    Entry(Spec),
    Group(Group),
}
#[derive(Clone,Debug,PartialEq)]
pub struct Group {
    pub kind: Kind,
    pub children: Vec<Node>,
    pub size: usize,
    pub completed: bool,
    /// The tool rows below that wait on a permission request, which show outside the group ([`partition_pending`]).
    pub pending: Vec<Spec>,
}
impl Group{fn new(kind: Kind) -> Self {
        Self { kind, children: Vec::new(), size: 0, completed: false, pending: Vec::new() }
    }
fn push(&mut self, spec: Spec, path: &[Kind]) {
        self.size += 1;
        let Some((&kind, rest)) = path.split_first() else {
            self.children.push(Node::Entry(spec));
            return;
        };
        if let Some(Node::Group(previous)) = self.children.last_mut()
            && previous.kind == kind
        {
            previous.push(spec, rest);
        } else {
            let mut child = Self::new(kind);
            child.push(spec, rest);
            self.children.push(Node::Group(child));
        }
    }
fn select_entries<'a, T>(&'a self, mut select: impl FnMut(&'a Spec) -> Option<T>) -> Vec<T> {
        let mut entries = Vec::new();
        self.each_entry(&mut |spec| entries.extend(select(spec)));
        entries
    }
pub fn each_entry<'a>(&'a self, each: &mut dyn FnMut(&'a Spec)) {
        for node in &self.children {
            match node {
                Node::Entry(spec) => each(spec),
                Node::Group(group) => group.each_entry(each),
            }
        }
    }
}
mod opencode_store {use super::*;pub struct Transcript;impl Transcript{pub fn keys(&self)->&[MessageKey]{&[]}pub fn position(&self,_:MessageKey)->Option<usize>{None}pub fn key(&self,_:&str)->Option<MessageKey>{None}}}
#[derive(Clone,Copy)]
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
mod reasoning{const REDACTED: &str = "[REDACTED]";
pub fn visible(text: &str) -> bool {
    !matches!(text.trim(), "" | REDACTED)
}}
pub enum Activity<'a> {
    Thought(&'a SessionMessageAssistant, &'a SessionMessageAssistantReasoning),
    Tool(&'a SessionMessageAssistantTool),
}
impl Activity<'_> {
    fn active(&self, closed: bool) -> bool {
        match self {
            Self::Thought(message, part) => {
                !closed
                    && part.time.as_ref().and_then(|time| time.completed).is_none()
                    && message.time.completed.is_none()
            }
            Self::Tool(tool) => matches!(
                tool.state,
                SessionMessageAssistantToolState::Streaming(_) | SessionMessageAssistantToolState::Running(_)
            ),
        }
    }
}
#[derive(Default)]
struct ActivityReasoning<'a> {
    run: Option<ReasoningRun<'a>>,
}
struct ReasoningRun<'a> {
    assistant: &'a SessionMessageAssistant,
    next: usize,
    parts: std::slice::Iter<'a, SessionMessageAssistantContentItem>,
}
impl<'a> ActivityReasoning<'a> {
    fn resolve(
        &mut self,
        assistant: &'a SessionMessageAssistant,
        ordinal: usize,
    ) -> Option<&'a SessionMessageAssistantReasoning> {
        if self.run.as_ref().is_none_or(|run| !std::ptr::eq(run.assistant, assistant) || ordinal < run.next) {
            self.run = Some(ReasoningRun { assistant, next: 0, parts: assistant.content.iter() });
        }
        let run = self.run.as_mut()?;
        let part = run.parts.by_ref().filter_map(|item| match item {
            SessionMessageAssistantContentItem::Reasoning(part) => Some(part),
            _ => None,
        }).nth(ordinal - run.next);
        match part {
            Some(part) => {
                run.next = ordinal + 1;
                Some(part)
            }
            None => {
                // An invalid ordinal must not hide a later valid one.
                self.run = None;
                None
            }
        }
    }
}
fn activity_items<'a, const WIDE: bool>(
    group: &Group,
    index: Messages<'a>,
    pending: &[Spec],
) -> (Vec<Activity<'a>>, usize) {
    let mut files = HashSet::new();
    let mut thoughts = ActivityReasoning::default();
    let items = group.select_entries(|spec| {
        if let Spec::Message(key) = spec {
            files.extend(instruction_path_refs(index.get(*key)));
        }
        if pending.contains(spec) {
            return None;
        }
        let Spec::Part { message, part } = spec else { return None };
        let assistant = index.assistant(*message)?;
        if WIDE && let Part::Reasoning(ordinal) = part && assistant.content.len() >= 128 {
            return thoughts.resolve(assistant, *ordinal).map(|part| Activity::Thought(assistant, part));
        }
        match part.resolve(assistant)? {
            SessionMessageAssistantContentItem::Reasoning(part) => Some(Activity::Thought(assistant, part)),
            SessionMessageAssistantContentItem::Tool(tool) => Some(Activity::Tool(tool)),
            _ => None,
        }
    });
    (items, files.len())
}
fn finished_tools(items: &[Activity<'_>]) -> Option<bool> {
    let mut failed = false;
    for item in items {
        let Activity::Tool(tool) = item else { return None };
        match &tool.state {
            SessionMessageAssistantToolState::Completed(result) => {
                failed |= result.metadata.as_ref().and_then(|m| m.get("error")).and_then(|v| v.as_bool()) == Some(true);
            }
            SessionMessageAssistantToolState::Error(_) => failed = true,
            _ => return None,
        }
    }
    (!items.is_empty()).then_some(failed)
}
pub fn activity_summary(items: &[Activity<'_>], instructions: usize, closed: bool) -> (String, bool) {
    let mut counts =
        [("command", 0), ("edit", 0), ("thought", 0), ("read", 0), ("tool", 0), ("instruction", instructions)];
    let mut add = |name: &str| {
        if let Some((_, count)) = counts.iter_mut().find(|(other, _)| *other == name) {
            *count += 1;
        }
    };
    let mut first_active = None;
    for item in items {
        let active = item.active(closed);
        if active && first_active.is_none() {
            first_active = Some(item);
        }
        match item {
            Activity::Thought(_, part) => {
                if !active && reasoning::visible(&part.text) {
                    add("thought");
                }
            }
            Activity::Tool(tool) => {
                let kind = ToolKind::of(&tool.name);
                if kind == ToolKind::Execute {
                    let metadata = tool_metadata(&tool.state);
                    let mut finished = false;
                    for call in execute_call_refs(metadata.get("toolCalls")) {
                        if call.status != ExecuteStatus::Running {
                            finished = true;
                            add(if ToolKind::of(call.tool) == ToolKind::Read { "read" } else { "tool" });
                        }
                    }
                    if !finished && !active {
                        add("tool");
                    }
                    continue;
                }
                if active {
                    continue;
                }
                add(match kind {
                    ToolKind::Shell => "command",
                    ToolKind::Read => "read",
                    ToolKind::Edit | ToolKind::Write | ToolKind::Patch => "edit",
                    _ => "tool",
                });
            }
        }
    }
    use std::fmt::Write as _;

    let mut label = String::new();
    for (name, count) in counts.into_iter().filter(|(_, count)| *count > 0) {
        if !label.is_empty() {
            label.push_str(", ");
        }
        let _ = write!(label, "{count} {name}{}", if count == 1 { "" } else { "s" });
    }
    if label.is_empty()
        && let Some(item) = first_active
    {
        label = busy_label(item);
    }
    (label, first_active.is_some())
}
fn busy_label(item: &Activity<'_>) -> String {
    let Activity::Tool(tool) = item else { return "Thinking…".to_owned() };
    let noun = match ToolKind::of(&tool.name) {
        ToolKind::Shell => "command",
        ToolKind::Execute => "code",
        _ => canonical_tool_name(&tool.name),
    };
    let verb = match tool.state {
        SessionMessageAssistantToolState::Streaming(_) => "Preparing",
        _ => "Running",
    };
    format!("{verb} {noun}…")
}
fn instruction_path_refs(message: Option<&SessionMessageInfo>) -> impl Iterator<Item = &str> + Clone {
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
pub(crate) fn parent(tool: &SessionMessageAssistantTool) -> Option<&str> {
    let metadata = match &tool.state {
        SessionMessageAssistantToolState::Running(s) => &s.metadata,
        SessionMessageAssistantToolState::Completed(s) => s.metadata.as_ref()?,
        SessionMessageAssistantToolState::Error(s) => s.metadata.as_ref()?,
        _ => return None,
    };
    metadata.get("proteus")?.get("parentCallId")?.as_str().filter(|id| !id.is_empty())
}
fn make(n:usize,mode:&str)->(Vec<SessionMessageInfo>,Group,Vec<Spec>){
 let mut content=Vec::new();let mut parts=Vec::new();let mut pending=Vec::new();let mut reasoning=0;
 for i in 0..n{
  if mode!="tools"{
   content.push(json!({"type":"text","text":""}));
   content.push(json!({"type":"reasoning","text":if i%7==0{""}else{"thinking"},"time":{"created":1,"completed":if i%17==0{None}else{Some(2)}}}));
   if i%7!=0{parts.push((Part::Reasoning(reasoning),Kind::Reasoning));}reasoning+=1;
  }
  let index=content.len();
  content.push(json!({"type":"tool","id":format!("c{i}"),"name":if i%3==0{"read"}else{"shell"},"time":{"created":1,"completed":2},"state":{"status":"completed","input":{},"content":[]}}));
  parts.push((Part::Tool(index),if i%3==0{Kind::Exploration}else{Kind::Activity}));
  if i%23==0 && mode=="pending"{pending.push(Spec::Part{message:MessageKey(0),part:Part::Tool(index)});}
 }
 let row=|id:&str|json!({"id":id,"type":"assistant","agent":"build","model":{"providerID":"p","id":"m"},"time":{"created":1},"content":content});
 let list:Vec<SessionMessageInfo>=serde_json::from_value(json!([row("msg_1"),row("msg_2")])).unwrap();
 let mut group=Group::new(Kind::Activity);
 if mode=="reverse"{parts.reverse();}
 for (part,kind) in parts {
  let spec=Spec::Part{message:MessageKey(0),part};
  if kind==Kind::Activity{group.push(spec,&[])}else{group.push(spec,&[kind])}
 }
 if mode=="irregular" && n>0{
  for (key,ordinal) in [(0,0),(1,1),(1,0),(0,usize::MAX),(0,0),(1,2),(0,1),(0,1),(0,n-1)]{
   group.push(Spec::Part{message:MessageKey(key),part:Part::Reasoning(ordinal)},&[Kind::Reasoning]);
  }
  group.push(Spec::Part{message:MessageKey(0),part:Part::Tool(0)},&[]);
  group.push(Spec::Part{message:MessageKey(1),part:Part::Text(0)},&[]);
  group.push(Spec::Part{message:MessageKey(2),part:Part::Reasoning(0)},&[]);
 }
 (list,group,pending)
}
fn same(a:&Activity,b:&Activity)->bool{
 match (a,b){
  (Activity::Thought(a,b),Activity::Thought(c,d))=>std::ptr::eq(*a,*c)&&std::ptr::eq(*b,*d),
  (Activity::Tool(a),Activity::Tool(b))=>std::ptr::eq(*a,*b),_=>false
 }
}
fn summarize(items:&[Activity],files:usize,pending:bool)->(String,bool){
 if files==0 && !pending && let Some(failed)=finished_tools(items){
  let roots=items.iter().filter(|item|matches!(item,Activity::Tool(call) if parent(call).is_none())).count();
  let count=if roots==0{items.len()}else{roots};
  return (format!("Инструменты · {count} {}",if failed{"✗"}else{"✓"}),false)
 }
 activity_summary(items,files,false)
}
#[test]fn exact_activity_order(){
 for n in [0,1,4,63,64,65,127,128,129,300,1024]{
  for mode in ["mixed","pending","reverse","irregular","tools"]{
   let (list,group,pending)=make(n,mode);let index=Messages::of(&list);
   let (a,af)=activity_items::<false>(&group,index,&pending);let (b,bf)=activity_items::<true>(&group,index,&pending);
   assert_eq!(af,bf);assert_eq!(a.len(),b.len());assert!(a.iter().zip(&b).all(|(a,b)|same(a,b)),"{n} {mode}");
   assert_eq!(summarize(&a,af,!pending.is_empty()),summarize(&b,bf,!pending.is_empty()));
  }
 }
}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let n:usize=a[2].parse().unwrap();let loops:usize=a[3].parse().unwrap();let mode=&a[4];let (list,group,pending)=make(n,mode);let index=Messages::of(&list);let before=memory();let t=std::time::Instant::now();
 for _ in 0..loops{let (items,files)=if old||group.size<128{activity_items::<false>(black_box(&group),index,&pending)}else{activity_items::<true>(black_box(&group),index,&pending)};black_box(summarize(&items,files,!pending.is_empty()));}
 let elapsed=t.elapsed().as_nanos();let after=memory();println!("{elapsed} {} {} {} {}",before.0,before.1,after.0,after.1);
}
