use opencode_api_types::*;
use std::{hash::{DefaultHasher, Hash, Hasher},hint::black_box,time::Instant};
mod grouping { use super::*;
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
fn row_value(item:&SessionMessageAssistantContentItem)->usize {
 match item {
   SessionMessageAssistantContentItem::Text(t)=>t.text.len()+usize::from(t.text.as_bytes().last().copied().unwrap_or(0)),
   SessionMessageAssistantContentItem::Tool(t)=>t.id.len()+t.name.len(),
   _=>0
 }
}
#[inline(never)]
fn old(msg:&SessionMessageInfo, expected:u64, refs:&[Part], scratch:&mut Vec<usize>)->usize {
 if shape(msg)!=expected {return 0}
 let SessionMessageInfo::Assistant(m)=msg else{return 0};
 scratch.extend(0..refs.len());scratch.sort_unstable();scratch.dedup();
 let answer=scratch.iter().map(|&at| refs[at].resolve(m).map_or(0,row_value)).sum();
 scratch.clear();answer
}
#[inline(never)]
fn new(msg:&SessionMessageInfo, expected:u64, refs:&[Part], scratch:&mut Vec<usize>, hint:Option<(usize,usize)>)->usize {
 if let Some((index,ordinal))=hint {
   if refs.is_empty(){return 0}
   if refs.len()==1 && matches!(refs[0],Part::Text(n) if n==ordinal) {
      let SessionMessageInfo::Assistant(m)=msg else{return 0};
      let Some(part @ SessionMessageAssistantContentItem::Text(_))=m.content.get(index) else{return 0};
      return row_value(part);
   }
 }else if shape(msg)!=expected {return 0}
 let SessionMessageInfo::Assistant(m)=msg else{return 0};
 scratch.extend(0..refs.len());scratch.sort_unstable();scratch.dedup();
 let answer=scratch.iter().map(|&at| refs[at].resolve(m).map_or(0,row_value)).sum();
 scratch.clear();answer
}
fn main() {
 let a:Vec<String>=std::env::args().collect();let n:usize=a[1].parse().unwrap();let count:usize=a[2].parse().unwrap();
 let mode=&a[3];let hint=a[4]=="yes";let loops:usize=a[5].parse().unwrap();
 let mut msg=fixture(n);let expected=shape(&msg);
 let refs:Vec<Part>=if count==0{vec![]}else{(0..(count-1).min(n)).map(|i|Part::Tool(n-1-i)).chain([Part::Text(0)]).collect()};
 let mut scratch=Vec::with_capacity(count);
 assert_eq!(old(&msg,expected,&refs,&mut scratch),new(&msg,expected,&refs,&mut scratch,hint.then_some((n,0))));
 let start=Instant::now();
 let mut checksum=0usize;
 for i in 0..loops {
  let SessionMessageInfo::Assistant(m)=&mut msg else{panic!()};
  let SessionMessageAssistantContentItem::Text(t)=m.content.last_mut().unwrap() else{panic!()};
  // Exact append operation, then render-decision phase.
  t.text.push(if i%2==0 {'x'}else{'y'});
  let msg=black_box(&msg);let refs=black_box(&refs[..]);
  let val=if mode=="old"{old(msg,black_box(expected),refs,&mut scratch)}else{new(msg,black_box(expected),refs,&mut scratch,black_box(hint.then_some((n,0))))};
  checksum=checksum.wrapping_add(black_box(val));
 }
 println!("{n} {count} {mode} {hint} {loops} {} {checksum}", start.elapsed().as_nanos());
}
