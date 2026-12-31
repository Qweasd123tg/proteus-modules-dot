use opencode_api_types::*;
use serde_json::{json,Value};
use std::{collections::{HashMap,HashSet},rc::Rc,cell::RefCell,hint::black_box,time::Instant};
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct MessageKey(pub u32);
mod grouping { #[derive(Clone,Debug,PartialEq)]pub struct Group; }
mod footer { #[derive(Clone,Debug,PartialEq)]pub struct CacheUsage; }
#[derive(Clone,Copy)]
struct Messages<'a>{visible:&'a[SessionMessageInfo]}
impl<'a> Messages<'a>{
fn get(&self,key:MessageKey)->Option<&'a SessionMessageInfo>{self.visible.get(key.0 as usize)}
fn assistant(&self,key:MessageKey)->Option<&'a SessionMessageAssistant>{match self.get(key)?{SessionMessageInfo::Assistant(a)=>Some(a),_=>None}}
}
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

fn tool<'a>(index: Messages<'a>, message: MessageKey, part: &Part) -> Option<&'a SessionMessageAssistantTool> {
    match part.resolve(index.assistant(message)?)? {
        SessionMessageAssistantContentItem::Tool(tool) => Some(tool),
        _ => None,
    }
}

mod old{use super::*;#[derive(Default)] pub struct Settings{pub depths:RefCell<HashMap<(MessageKey,Part),u16>>}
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
        // Short projections cannot fill the bounded index. Keep the lookup loop unchanged for those pages.
        if rows.len() <= CALL_LIMIT {
            self.nest_rows::<false>(rows, lookup, toggles, blocked);
        } else {
            self.nest_rows::<true>(rows, lookup, toggles, blocked);
        }
    }

    fn nest_rows<const PRUNE: bool>(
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

    pub(crate) fn depth(&self, message: MessageKey, part: Part) -> u16 {
        self.depths.borrow().get(&(message, part)).copied().unwrap_or_default()
    }
}

}
mod new{use super::*;#[derive(Default)] pub struct Settings{pub depths:RefCell<HashMap<(MessageKey,Part),u16>>}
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

}

fn fixture(n:usize, first:usize, seed:u64, random:bool)->(Vec<SessionMessageInfo>,Vec<Spec>,Toggles,HashSet<String>) {
 let mut rng=seed;
 let mut next=||{rng=rng.wrapping_mul(6364136223846793005).wrapping_add(1);(rng>>32)as usize};
 let mut content=Vec::<Value>::with_capacity(n);
 let mut rs=Vec::with_capacity(n);
 let mut blocked=HashSet::new();
 let toggles=Toggles::default();
 for i in 0..n {
  let id=if random && next()%5==0{format!("x{}",i.saturating_sub(next()%20))}else{format!("x{i}")};
  let code=if random{next()%7==0}else{first<n && i%31==0};
  if code && random && next()%2==0{toggles.details("a",&id).flip();}
  if random && next()%7==0{blocked.insert(id.clone());}
  let mut state=json!({"status":"completed","input":{},"content":[]});
  if i>=first && (i==first || first==0 || (random && next()%3==0)) {
    let parent=format!("x{}",i.saturating_sub(if random{next()%700+1}else{1}));
    state["metadata"]=json!({"proteus":{"parentCallId":parent}});
  } else if random {
    match next()%5{
    0=>state["metadata"]=json!({"proteus":{"parentCallId":""}}),
    1=>state["metadata"]=json!({"proteus":{"parentCallId":7}}),
    2=>state["metadata"]=json!({"proteus":"not an object"}),
    _=>{}
    }
  }
  content.push(json!({"type":"tool","id":id,"name":if code{"code_mode"}else{"read_file"},"state":state,"time":{"created":1,"completed":2}}));
  if random && next()%39==0 { rs.push(Spec::Message(MessageKey(1))); }
  if random && next()%41==0 { rs.push(Spec::Part{message:MessageKey(0),part:Part::Tool(n+2)}); }
  if random && next()%13==0 { rs.push(Spec::Footer(MessageKey(0))); }
  rs.push(Spec::Part{message:MessageKey(0),part:Part::Tool(i)});
 }
 let messages=serde_json::from_value(json!([
 {"id":"a","type":"assistant","agent":"build","model":{"providerID":"p","id":"m"},"time":{"created":1},"content":content},
 {"id":"u","type":"user","time":{"created":1},"text":"user"}
 ])).unwrap();
 (messages,rs,toggles,blocked)
}
fn parity(){
 let mut count=0;
 for n in [0usize,1,3,10,100,511,512,513,514,1023,1024,1025,2048,4096]{
 for first in [0,1,n/2,n.saturating_sub(1),n,n+1]{
 for seed in 0..12 {
  let (m,r,t,b)=fixture(n,first,seed,true);let index=Messages{visible:&m};
  let blocked=b.iter().map(String::as_str).collect();
  let (o,p)=(old::Settings::default(),new::Settings::default());
  // stale depth maps must be cleared for both no-parent and parent routes.
  o.depths.borrow_mut().insert((MessageKey(0),Part::Tool(0)),9);
  p.depths.borrow_mut().insert((MessageKey(0),Part::Tool(0)),9);
  let (mut a,mut z)=(r.clone(),r);
  o.nest(&mut a,index,&t,&blocked);p.nest(&mut z,index,&t,&blocked);
  assert_eq!(a,z,"rows n={n} first={first} seed={seed}");
  assert_eq!(*o.depths.borrow(),*p.depths.borrow(),"depths n={n} first={first} seed={seed}");
  count+=1;
 }}}
 println!("parity {count}");
}
fn run(n:usize,first:usize,iters:usize,mode:&str){
 let (mut m,mut r,t,b)=fixture(n,first,1,false);
 if n==1200 && first==n {
    let mut out=Vec::new();r.clear();
    let SessionMessageInfo::Assistant(a)=m.remove(0) else {unreachable!()};
    let user=m.pop().unwrap();
    let mut template=a.clone();template.content.clear();
    for (i,chunk) in a.content.chunks(6).enumerate(){
       let mut u=user.clone();
       if let SessionMessageInfo::User(x)=&mut u{x.id.0=format!("u_{i}");}
       let k=MessageKey(out.len() as u32);
       out.push(u);r.push(Spec::Message(k));
       let mut assistant=template.clone();assistant.id.0=format!("a_{i}");assistant.content=chunk.to_vec();
       let k=MessageKey(out.len() as u32);out.push(SessionMessageInfo::Assistant(assistant));
       for j in 0..chunk.len(){r.push(Spec::Part{message:k,part:Part::Tool(j)});}
    }
    m=out;
 }
 let blocked=b.iter().map(String::as_str).collect();
 let ix=Messages{visible:&m};
 let (o,p)=(old::Settings::default(),new::Settings::default());
 let mut work=r.clone();
 let mut measure=|mode:&str|{
 let start=Instant::now();
 let cpu_before=cpu();
 for _ in 0..iters{
  work.clone_from(&r);
  if mode=="B" {p.nest(&mut work,ix,&t,&blocked);}else{o.nest(&mut work,ix,&t,&blocked);}
  black_box(&work);
 }
 let elapsed=start.elapsed().as_secs_f64()*1e9;
 let cp=cpu()-cpu_before;
 println!("{mode} n={n} first={first} wall={:.3} cpu={:.3} length={}",elapsed/iters as f64,cp as f64/iters as f64,work.len()); };
 if mode=="paired" {
  let orders=[["A","B","A2"],["B","A2","A"],["A2","A","B"],["A","A2","B"],["B","A","A2"],["A2","B","A"]];
  for j in 0..9 {for x in orders[j%orders.len()] {measure(x);}}
 } else {measure(mode);}
}
fn cpu()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn main(){let a:Vec<String>=std::env::args().collect(); if a.len()==1{parity();return;}run(a[1].parse().unwrap(),a[2].parse().unwrap(),a[3].parse().unwrap(),&a[4]);}
