use opencode_api::generated::*;
use opencode_store::{Data, Options, Changes, Dirty, SessionStatus, State as Store};
use opencode_api::{client::Client,memory::Memory};
use regex::Regex;
use std::{collections::{HashSet,HashMap},sync::{Arc,LazyLock},time::Instant,hint::black_box};
use serde_json::{Value,json};
use opencode_util::time;
const ROWS: usize = 5;
static AGENT: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"@([A-Za-z0-9_]+) subagent").expect("valid regex"));

#[derive(Clone, Debug, PartialEq)]
struct Entry {
    session: SessionID,
    agent: String,
    title: String,
    running: bool,
    /// Running jobs in its tree. A subagent stays active while any of them runs.
    jobs: Vec<String>,
    current: bool,
    prefix: String,
}

impl Entry {
    fn active(&self) -> bool {
        active(self.running, !self.jobs.is_empty())
    }
}

fn active(running: bool, has_jobs: bool) -> bool {
    running || has_jobs
}

#[derive(Default)]
struct State {
    entries: Vec<Entry>,
    selected: usize,
    /// Session at the center of the selection.
    centered: Option<SessionID>,
    was_active: bool,
    filter: bool,
    /// Flushed revision of the current entries; None for an unflushed or inactive projection.
    revision: Option<u64>,
    offset: usize,
}

impl State {
    fn reusable(&self, filter: bool, revision: Option<u64>, handoff: Option<(u64, u64)>) -> bool {
        self.was_active
            && self.filter == filter
            && handoff.is_some_and(|(from, to)| {
                from < to && self.revision == Some(from) && revision == Some(to)
            })
    }

    fn move_to(&mut self, next: usize, center: bool) {
        self.selected = next;
        self.scroll_to_index(next, center);
    }

    fn scroll_to_index(&mut self, index: usize, center: bool) {
        let len = self.entries.len();
        let height = len.min(ROWS);
        if center {
            self.offset = clamp_offset(index as isize - (height / 2) as isize, len);
            return;
        }
        if index >= self.offset + height {
            self.offset = clamp_offset((index + 1) as isize - height as isize, len);
        }
        if index < self.offset {
            self.offset = clamp_offset(index as isize, len);
        }
    }
}


fn project_entries(state: &Store, current: &SessionID, filter: bool) -> Vec<Entry> {
    let owned = state.owned_jobs_for(&SessionID::from(state.root(current)));
    let family = family(state, current);
    // Keep the old single reservation when most rows match the filter.
    let mut entries = Vec::with_capacity(family.len());
    entries.extend(family.into_iter().filter_map(|(session, prefix)| {
        let jobs = owned.get(session.id.as_str()).map(Vec::as_slice).unwrap_or_default();
        let running = state.status(&session.id) == SessionStatus::Running;
        (active(running, !jobs.is_empty()) == filter).then(|| Entry {
            jobs: jobs.iter().map(|job| job.id().to_owned()).collect(),
            ..entry(session, prefix, current, running)
        })
    }));
    entries
}

fn entry(session: &SessionInfo, prefix: String, current: &SessionID, running: bool) -> Entry {
    let title = title(session);
    let found = AGENT.captures(&title);
    let agent = match (&session.agent, &found) {
        (Some(agent), _) => titlecase(&agent.0),
        (None, Some(found)) => titlecase(&found[1]),
        (None, None) => "Subagent".to_owned(),
    };
    let marker = found.and_then(|found| found.get(0).map(|marker| marker.range()));
    let title = match marker {
        Some(marker) => title_without_marker(title, marker),
        None => title,
    };
    Entry {
        current: session.id == *current,
        session: session.id.clone(),
        agent,
        title,
        running,
        jobs: Vec::new(),
        prefix,
    }
}

fn title_without_marker(title: String, matched: std::ops::Range<usize>) -> String {
    let left = title[..matched.start].trim_start();
    let right = title[matched.end..].trim_end();
    if left.is_empty() {
        return if right.is_empty() { title } else { right.trim_start().to_owned() };
    }
    if right.is_empty() {
        return left.trim_end().to_owned();
    }
    // Preserve whitespace on both sides of the marker when it is internal.
    let mut stripped = String::with_capacity(left.len() + right.len());
    stripped.push_str(left);
    stripped.push_str(right);
    stripped
}

/// `sessionFamily`: every descendant of the root of `id`, depth first, each with its tree prefix.
fn family<'a>(store: &'a Store, id: &SessionID) -> Vec<(&'a SessionInfo, String)> {
    let Some(mut root) = store.session(id) else { return Vec::new() };
    let mut seen = HashSet::from([&root.id]);
    // Stop at the last loaded root: pending/unknown parents have no row here.
    while let Some(parent) = root.parent_id.as_ref().and_then(|parent| store.session(parent)) {
        if !seen.insert(&parent.id) {
            break;
        }
        root = parent;
    }
    family_rows(&root.id, store.loaded_sessions())
}

// Keep the first child in the map itself. A single-child group never allocates a separate list.
enum Children<'a> {
    One(&'a SessionInfo),
    Many(Vec<&'a SessionInfo>),
}

impl<'a> Children<'a> {
    fn push(&mut self, session: &'a SessionInfo) {
        match self {
            Self::One(first) => {
                let mut group = Vec::with_capacity(4);
                group.extend([*first, session]);
                *self = Self::Many(group);
            }
            Self::Many(group) => group.push(session),
        }
    }

    fn as_slice(&self) -> &[&'a SessionInfo] {
        match self {
            Self::One(session) => std::slice::from_ref(session),
            Self::Many(group) => group,
        }
    }
}

fn family_rows<'a>(
    root: &SessionID,
    sessions: impl Iterator<Item = &'a SessionInfo>,
) -> Vec<(&'a SessionInfo, String)> {
    let mut children: HashMap<&SessionID, Children<'a>> = HashMap::new();
    for session in sessions {
        if let Some(parent) = &session.parent_id {
            children.entry(parent).and_modify(|group| group.push(session)).or_insert(Children::One(session));
        }
    }
    // Take groups on first descent, so families elsewhere in the store are
    // not sorted and a repeated parent can never expand its children twice.
    // Stable ties keep their original store order.
    let mut take = |id: &SessionID| {
        let mut group = children.remove(id)?;
        if let Children::Many(sessions) = &mut group {
            sessions.sort_by(|a, b| b.time.updated.total_cmp(&a.time.updated));
        }
        Some((group, 0))
    };
    let Some(first) = take(root) else { return Vec::new() };
    let mut out: Vec<(&SessionInfo, String)> = Vec::new();
    // Store the parent's one-based row position; zero means a root-level row.
    let mut stack = vec![(first, 0usize)];
    while let Some(((siblings, index), parent)) = stack.last_mut() {
        let siblings = siblings.as_slice();
        let Some(&session) = siblings.get(*index) else {
            stack.pop();
            continue;
        };
        *index += 1;
        let last = *index == siblings.len();
        let prefix = parent.checked_sub(1).map_or_else(String::new, |index| child_guide(&out[index].1, last));
        out.push((session, prefix));
        if let Some(next) = take(&session.id) {
            stack.push((next, out.len()));
        }
    }
    out
}

/// A child inherits its parent's guide, replacing the parent's branch with its continuation.
fn child_guide(parent: &str, last: bool) -> String {
    let branch = if last { "└─ " } else { "├─ " };
    if parent.is_empty() {
        // The first generation has no branch and contributes no continuation.
        return branch.to_owned();
    }
    let (stem, continuation) = match parent.strip_suffix("└─ ") {
        Some(stem) => (stem, "   "),
        None => (parent.strip_suffix("├─ ").expect("a nonempty tree guide ends in a branch"), "│  "),
    };
    let mut guide = String::with_capacity(stem.len() + continuation.len() + branch.len());
    guide.push_str(stem);
    guide.push_str(continuation);
    guide.push_str(branch);
    guide
}

pub fn title(session: &SessionInfo) -> String {
    title_text(session).into_owned()
}

fn title_text(session: &SessionInfo) -> std::borrow::Cow<'_, str> {
    if let Some(title) = &session.title {
        return title.as_str().into();
    }
    let kind = if session.parent_id.is_some() { "Child" } else { "New" };
    let created = time::iso(session.time.created as i64).or_else(|| time::iso(0)).unwrap_or_default();
    format!("{kind} session - {created}").into()
}

pub fn titlecase(text: &str) -> String {
    let word = |char: char| char.is_ascii_alphanumeric() || char == '_';
    let mut previous = None;
    text.chars()
        .map(|char| {
            let start = word(char) && !previous.is_some_and(word);
            previous = Some(char);
            if start { char.to_ascii_uppercase() } else { char }
        })
        .collect()
}
fn clamp_offset(y: isize, len: usize) -> usize {
    y.clamp(0, len.saturating_sub(ROWS) as isize) as usize
}

#[inline(never)]
fn old_update(data:&Data, session:&SessionID, filter:bool, active:bool, state:&mut State) {
    if !active {
        state.entries.clear();
        if state.was_active { state.centered=None; state.selected=0; }
        state.was_active=false;
        return;
    }
    state.entries=data.read(|store|project_entries(store,session,filter));
    // Original postlude.
    if state.centered.as_ref()!=Some(session) && !state.entries.is_empty() {
        let next=state.entries.iter().position(|entry|entry.current).unwrap_or(0);
        state.centered=Some(session.clone());state.selected=next;state.scroll_to_index(next,true);
    }
    state.was_active=true;
    if state.selected>=state.entries.len() {
        let last=state.entries.len().saturating_sub(1);state.move_to(last,false);
    }
}
#[inline(never)]
fn new_update(data:&Data, session:&SessionID, filter:bool, active:bool, state:&mut State, changes:Option<&Changes>)->bool {
    if !active {
        state.entries.clear();
        if state.was_active { state.centered=None; state.selected=0; }
        state.was_active=false;state.revision=None;
        return false;
    }
    let (revision,reusable)=match changes.and_then(Changes::content_handoff) {
        Some(handoff)=> {
            let revision=data.flushed_revision();
            (revision,state.reusable(filter,revision,Some(handoff)))
        },
        None=>(None,false),
    };
    let entries=(!reusable).then(||data.read(|store|project_entries(store,session,filter)));
    if let Some(entries)=entries {state.entries=entries;}
    state.revision=revision;
    // Same postlude (plus filter witness).
    if state.centered.as_ref()!=Some(session) && !state.entries.is_empty() {
        let next=state.entries.iter().position(|entry|entry.current).unwrap_or(0);
        state.centered=Some(session.clone());state.selected=next;state.scroll_to_index(next,true);
    }
    state.was_active=true;
    state.filter=filter;
    if state.selected>=state.entries.len() {
        let last=state.entries.len().saturating_sub(1);state.move_to(last,false);
    }
    reusable
}
fn same(a:&State,b:&State) {
    assert_eq!(a.entries,b.entries);assert_eq!(a.selected,b.selected);assert_eq!(a.offset,b.offset);
    assert_eq!(a.centered,b.centered);assert_eq!(a.was_active,b.was_active);
}
fn id(i:usize)->SessionID {SessionID(format!("ses_{i:032x}"))}
fn info(i:usize,parent:Option<usize>,seed:usize)->SessionInfo {
    let mut s=SessionInfo::default();s.id=id(i);s.parent_id=parent.map(id);
    s.title=Some(format!("Review @explore subagent {} {}",i,seed));
    s.time.created=(i+1) as f64;s.time.updated=((i*3+seed)%17) as f64;
    s.project_id="proj_a".into();s.location.directory="/work".into();s
}
fn emit(data:&Data, n:usize, kind:&str, body:Value, loc:&str) {
    let dur=body.get("sessionID").filter(|_|kind.starts_with("session.")).map(|owner|json!({"aggregateID":owner,"seq":n,"version":1}));
    let mut wire=json!({"id":format!("evt_{n}"),"created":n,"type":kind,"location":{"directory":loc},"data":body});
    if let Some(dur)=dur {wire["durable"]=dur;}
    data.apply([serde_json::from_value::<V2Event>(wire).unwrap()]);
}
fn start_text(d:&Data, n:&mut usize, root:&SessionID) {
    *n+=1;emit(d,*n,"session.step.started",json!({"sessionID":root,"assistantMessageID":"msg_a","agent":"build","model":{"providerID":"p","id":"m"},"started":*n}),"/work");
    *n+=1;emit(d,*n,"session.text.started",json!({"sessionID":root,"assistantMessageID":"msg_a","ordinal":0}),"/work");
}
fn delta(d:&Data,n:&mut usize,root:&SessionID) {
    *n+=1;emit(d,*n,"session.text.delta",json!({"sessionID":root,"assistantMessageID":"msg_a","ordinal":0,"delta":"x"}),"/work");
}
fn new_data(runtime:&tokio::runtime::Runtime,total:usize,family:usize)->Data {
    let d=Data::new(Client::with_transport("http://localhost:4096",Arc::new(Memory::new(vec![]))).unwrap(),Options{directory:"/work".into(),..Default::default()},runtime.handle().clone(),||Ok(()));
    for i in 0..total {
        let parent= if i==0 {None} else if i<=family {Some(if i%5==0 {i-1}else{0})} else if (i-family-1)%4==0 {None}else{Some(i-(i-family-1)%4)};
        d.remember(info(i,parent,0));
        if i>0 && i<=family && i%3!=0 {d.set_status(&id(i),SessionStatus::Running);}
    }
    d
}
fn take<'a>(d:&'a Data,seen:&mut u64,dirty:&'a mut Dirty)->Changes<'a> {
    let from=*seen;let (to,flushed)=d.take_changes_certified(dirty);*seen=to;
    if flushed {Changes::with_handoff(dirty,d,from,to)} else {Changes::new(dirty,d)}
}
fn replay(runtime:&tokio::runtime::Runtime) {
    let mut checks=0;
    for seed in 0..16 {
        let data=new_data(runtime,32,8);let root=id(0);
        let mut sequence=10_000+seed*100;start_text(&data,&mut sequence,&root);
        let mut dirty=Dirty::default();let mut seen=0;
        let mut a=State::default();let mut b=State::default();let filter=seed%3!=0;let current=if seed%2==0 {root.clone()} else {id(2)};
        {let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none());}
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,None));same(&a,&b);checks+=1;
        assert_eq!(b.revision,None);
        for i in 0..5 {
            delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_some());
            old_update(&data,&current,filter,true,&mut a);assert_eq!(new_update(&data,&current,filter,true,&mut b,Some(&c)),i!=0);same(&a,&b);checks+=1;
        }
        // Relevant outer and pure-content nested before the outer projection.
        data.remember(info(2,Some(0),seed+20));
        let mut outer_dirty=Dirty::default();let outer=take(&data,&mut seen,&mut outer_dirty);assert!(outer.content_handoff().is_none());
        delta(&data,&mut sequence,&root);let inner=take(&data,&mut seen,&mut dirty);assert!(inner.content_handoff().is_some());
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&inner)));same(&a,&b);checks+=1;
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&outer)));same(&a,&b);checks+=1;
        // A content handoff overtaken by a relevant write must not reuse at its older to.
        delta(&data,&mut sequence,&root);let stale=take(&data,&mut seen,&mut outer_dirty);assert!(stale.content_handoff().is_some());
        data.set_status(&id(5),SessionStatus::Idle);
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&stale)));same(&a,&b);checks+=1;
        {let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none());old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;}
        // Permission work earlier in the view publishes after the content token.
        delta(&data,&mut sequence,&root);let stale=take(&data,&mut seen,&mut outer_dirty);
        sequence+=1;emit(&data,sequence,"permission.asked",json!({"id":"per_overtake","sessionID":id(2),"action":"read","resources":["note"],"save":[]}),"/work");
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&stale)));same(&a,&b);checks+=1;
        // Direct refresh may see a relevant change not yet taken by the app.
        data.remember(info(2,Some(0),seed+1000));
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,None));same(&a,&b);checks+=1;
        {let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none());old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;}
        // Relevant parent replacement, agent selection, live job start/end,
        // permission/form/global/foreign events all fall through even if a delta shares the batch.
        data.remember(info(3,Some(2),100+seed));
        sequence+=1;emit(&data,sequence,"session.agent.selected",json!({"sessionID":id(2),"agent":"worker"}),"/work");
        sequence+=1;emit(&data,sequence,"experimental.job.updated",json!({"info":{"kind":"codemode","id":"job_test","sessionID":id(2),"status":"running","time":{"started":1}}}),"/work");
        for event in 0..5 {
            if event==1 {sequence+=1;emit(&data,sequence,"experimental.job.updated",json!({"info":{"kind":"codemode","id":"job_test","sessionID":id(2),"status":"completed","time":{"started":1}}}),"/work");}
            if event==2 {sequence+=1;emit(&data,sequence,"permission.asked",json!({"id":"per_test","sessionID":id(2),"action":"read","resources":["note"],"save":[]}),"/work");}
            if event==3 {sequence+=1;emit(&data,sequence,"form.created",json!({"form":{"id":"frm_test","sessionID":id(2),"title":"Choose","fields":[]}}),"/work");}
            if event==4 {sequence+=1;emit(&data,sequence,"form.created",json!({"form":{"id":"frm_foreign","sessionID":"global","title":"Other","fields":[]}}),"/foreign");}
            delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);assert!(c.content_handoff().is_none(),"event={event}");
            old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        }
        assert_eq!(b.revision,None);
        delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);
        old_update(&data,&current,filter,true,&mut a);assert!(!new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        // Hover/selection invalidation still runs the exact postlude on reuse,
        // local filter toggles and close/reopen must rebuild.
        delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);
        a.selected=999;b.selected=999;
        old_update(&data,&current,filter,true,&mut a);assert!(new_update(&data,&current,filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        old_update(&data,&current,!filter,true,&mut a);assert!(!new_update(&data,&current,!filter,true,&mut b,None));same(&a,&b);checks+=1;
        old_update(&data,&current,!filter,false,&mut a);assert!(!new_update(&data,&current,!filter,false,&mut b,None));same(&a,&b);checks+=1;
        delta(&data,&mut sequence,&root);let c=take(&data,&mut seen,&mut dirty);old_update(&data,&current,!filter,true,&mut a);assert!(!new_update(&data,&current,!filter,true,&mut b,Some(&c)));same(&a,&b);checks+=1;
        // With no origin certificate (including unflushed/synthetic), never reuse.
        let unknown=Changes::new(&dirty,&data);old_update(&data,&current,!filter,true,&mut a);assert!(!new_update(&data,&current,!filter,true,&mut b,Some(&unknown)));same(&a,&b);assert_eq!(b.revision,None);checks+=1;
    }
    eprintln!("replay {checks} projection/selection pairs");
}
fn sched()->u64 {std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn run(runtime:&tokio::runtime::Runtime,total:usize,family:usize,kind:&str,filter:bool) {
    let data=new_data(runtime,total,family);let root=id(0);let mut seq=10_000;
    start_text(&data,&mut seq,&root);let mut dirty=Dirty::default();let mut seen=0;
    {let _=take(&data,&mut seen,&mut dirty);}
    let active=kind!="hidden";
    let mut initial_a=State::default();let mut initial_b=State::default();
    old_update(&data,&root,filter,active,&mut initial_a);new_update(&data,&root,filter,active,&mut initial_b,None);same(&initial_a,&initial_b);
    // First content after local/relevant refresh establishes a real witness.
    delta(&data,&mut seq,&root);
    {let c=take(&data,&mut seen,&mut dirty);old_update(&data,&root,filter,active,&mut initial_a);assert!(!new_update(&data,&root,filter,active,&mut initial_b,Some(&c)));same(&initial_a,&initial_b);}
    let before=data.flushed_revision();
    if active {assert_eq!(initial_b.revision,before);}
    if kind=="info" {data.remember(info(0,None,99));} else {delta(&data,&mut seq,&root);}
    let c=take(&data,&mut seen,&mut dirty);
    let change=if kind=="direct" {None}else{Some(&c)};
    assert_eq!(c.content_handoff().is_some(),kind!="info");
    let ordinary_iterations=if total<=16 {100_000}else if total<=256 {6000}else if total<=1000 {1000}else{80};
    let timed=|new:bool|->(u64,u64) {
        let iterations=if kind=="content" && new {5_000_000}else if kind=="hidden" {5_000_000}else{ordinary_iterations};
        let mut state=State::default();old_update(&data,&root,filter,active,&mut state);
        if new {new_update(&data,&root,filter,active,&mut state,None);}
        let t=sched();let wall=Instant::now();
        for _ in 0..iterations {
            // Repeat the same valid isolated projection handoff with its predecessor
            // witness reset. Actual successive event handoffs tested in replay above.
            if kind=="content" {state.revision=before;}
            if new {black_box(new_update(black_box(&data),&root,filter,active,&mut state,change));}
            else {old_update(black_box(&data),&root,filter,active,&mut state);}
            black_box(&state.entries);
        }
        ((sched()-t)/iterations as u64,(wall.elapsed().as_nanos()/iterations as u128)as u64)
    };
    for k in 0..9 {
        let (a,b,c)=if k%2==0 {(timed(false),timed(true),timed(false))}else{let b=timed(true);(timed(false),b,timed(false))};
        println!("{total},{family},{kind},{filter},{k},{},{},{},{},{},{}",a.0,b.0,c.0,a.1,b.1,c.1);
    }
}
fn take_control(runtime:&tokio::runtime::Runtime,kind:&str) {
    let timed=|certified:bool|->(u64,u64) {
        let data=new_data(runtime,10,4);let mut dirty=Dirty::default();let mut seen=0;
        let iterations=if kind=="handoff-empty" {1_000_000}else{300_000};
        let t=sched();let wall=Instant::now();
        for i in 0..iterations {
            if kind=="handoff-status" {data.set_status(&id(1),if i%2==0{SessionStatus::Idle}else{SessionStatus::Running});}
            if certified {
                let from=seen;let (to,flushed)=data.take_changes_certified(&mut dirty);seen=to;
                let c=if flushed{Changes::with_handoff(&dirty,&data,from,to)}else{Changes::new(&dirty,&data)};
                black_box(&c);
            }else{
                seen=data.take_changes(&mut dirty);
                let c=Changes::new(&dirty,&data);black_box(&c);
            }
            black_box(seen);
        }
        ((sched()-t)/iterations as u64,(wall.elapsed().as_nanos()/iterations as u128)as u64)
    };
    for k in 0..9 {
        let (a,b,c)=if k%2==0{(timed(false),timed(true),timed(false))}else{let b=timed(true);(timed(false),b,timed(false))};
        println!("10,4,{kind},true,{k},{},{},{},{},{},{}",a.0,b.0,c.0,a.1,b.1,c.1);
    }
}
fn main(){
    let runtime=tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
    replay(&runtime);
    for (n,f) in [(1,0),(2,1),(10,4),(256,4),(1000,4),(10000,4),(1000,64)] {run(&runtime,n,f,"content",true);}
    for (n,f) in [(1,0),(2,1),(10,4),(256,4),(1000,64)] {run(&runtime,n,f,"info",true);}
    for (n,f) in [(2,1),(10,4),(256,4)] {run(&runtime,n,f,"direct",true);}
    for (n,f) in [(2,1),(10000,4)] {run(&runtime,n,f,"hidden",true);}
    run(&runtime,1000,64,"content",false);
    take_control(&runtime,"handoff-empty");
    take_control(&runtime,"handoff-status");
}
