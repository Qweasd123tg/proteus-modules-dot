use opencode_api::generated::*;
use opencode_store::{State,Data,Options};
use opencode_api::{client::Client,memory::Memory};
use std::{collections::HashSet,sync::Arc,time::Instant};
use std::hint::black_box;
use serde_json::json;
const RECENT_LIMIT: usize = 8;
/// Without a query, keep every attention row and only the best ordinary recents.
fn ranked_sessions<'a>(
    sessions: impl Iterator<Item = (&'a SessionInfo, Option<char>)>,
    recent_only: bool,
    tabs: &HashSet<String>,
    current: Option<&str>,
) -> Vec<(&'a SessionInfo, Option<char>)> {
    if !recent_only {
        let mut sessions: Vec<_> = sessions.collect();
        sessions.sort_by(|(a, am), (b, bm)| {
            bm.is_some().cmp(&am.is_some()).then(b.time.updated.total_cmp(&a.time.updated))
        });
        return sessions;
    }

    let mut attention = Vec::new();
    let mut recent: Vec<&SessionInfo> = Vec::new();
    for (session, mark) in sessions {
        // Open tabs already have a strip entry; only background tabs needing attention also show here.
        if tabs.contains(session.id.as_str()) && (mark.is_none() || current == Some(session.id.as_str())) {
            continue;
        }
        if mark.is_some() {
            attention.push((session, mark));
            continue;
        }
        if attention.len() >= RECENT_LIMIT {
            continue;
        }
        // Equal timestamps keep arrival order, as the stable full sort did.
        let at = recent.partition_point(|row| row.time.updated.total_cmp(&session.time.updated).is_ge());
        if at < RECENT_LIMIT {
            if recent.len() == RECENT_LIMIT {
                recent.pop();
            }
            recent.insert(at, session);
        }
    }
    attention.sort_by(|(a, _), (b, _)| b.time.updated.total_cmp(&a.time.updated));
    let room = RECENT_LIMIT.saturating_sub(attention.len());
    attention.extend(recent.into_iter().take(room).map(|session| (session, None)));
    attention
}

/// Dispatch the attention projection once under the same immutable Store read.
/// If neither published request list has an item, every family has no attention.
/// Any nonempty list (including global or unrelated requests) keeps the old mapper.
fn ranked_open_sessions<'a>(
    store: &opencode_store::State,
    sessions: impl Iterator<Item = &'a SessionInfo>,
    recent_only: bool,
    tabs: &HashSet<String>,
    current: Option<&str>,
) -> Vec<(&'a SessionInfo, Option<char>)> {
    if store.has_waiting_requests() {
        ranked_sessions(sessions.map(|session| (session, attention(store, &session.id))), recent_only, tabs, current)
    } else {
        ranked_sessions(sessions.map(|session| (session, None)), recent_only, tabs, current)
    }
}

fn old_rows<'a>(
    store: &'a State,
    recent: &'a [SessionInfo],
    matched: Option<&'a SessionInfo>,
) -> impl Iterator<Item = &'a SessionInfo> {
    let mut seen = HashSet::new();
    store
        .loaded_sessions()
        .chain(recent.iter())
        .chain(matched)
        .filter(move |&session| {
            let exact = Some(&session.id) == matched.map(|matched| &matched.id);
            (exact || (session.parent_id.is_none() && session.time.archived.is_none()))
                && seen.insert(&session.id)
        })
}
enum Attention { Permission, Question }
pub(crate) fn session_attention(state: &State, session: &SessionID) -> Option<Attention> {
    let root = state.root(session);
    family_attention(state, root, state.family(root))
}

fn family_attention(state: &State, root: &str, family: &[SessionID]) -> Option<Attention> {
    if state.family_has_permission(root, family) {
        Some(Attention::Permission)
    } else if state.family_has_form(root, family) {
        Some(Attention::Question)
    } else {
        None
    }
}

fn attention(store: &State, id: &SessionID) -> Option<char> {
    session_attention(store, id).map(|attention| match attention {
        Attention::Permission => '!',
        Attention::Question => '?',
    })
}
#[inline(never)]
fn old<'a>(store:&'a State, recent:&'a [SessionInfo], matched:Option<&'a SessionInfo>, only:bool, tabs:&HashSet<String>,current:Option<&str>)->Vec<(&'a SessionInfo,Option<char>)>{
    ranked_sessions(old_rows(store,recent,matched).map(|session| (session, attention(store, &session.id))),only,tabs,current)
}
#[inline(never)]
fn new<'a>(store:&'a State, recent:&'a [SessionInfo], matched:Option<&'a SessionInfo>, only:bool, tabs:&HashSet<String>,current:Option<&str>)->Vec<(&'a SessionInfo,Option<char>)>{
    ranked_open_sessions(store,old_rows(store,recent,matched),only,tabs,current)
}
fn session(i:usize,stamp:f64,child:bool,archived:bool,title:&str)->SessionInfo{
    let mut s=SessionInfo::default(); s.id=format!("ses_{i:032x}").into();
    s.time.updated=stamp; s.time.archived=archived.then_some(1.);
    s.parent_id=child.then(|| "ses_00000000000000000000000000000000".into());
    s.project_id="proj_a".into(); s.location.directory="/work".into();s.title=Some(title.into()); s
}
fn mk_data(runtime:&tokio::runtime::Runtime)->Data{
    Data::new(Client::with_transport("http://localhost:4096", Arc::new(Memory::new(vec![]))).unwrap(),
      Options{directory:"/work".into(),..Default::default()},runtime.handle().clone(),||Ok(()))
}
fn emit(d:&Data,seq:usize,ty:&str,body:serde_json::Value){
    d.apply([serde_json::from_value::<V2Event>(json!({"id":format!("evt_{seq}"),"created":seq,
        "type":ty,"location":{"directory":"/work"},"data":body})).unwrap()]);
}
fn perm(d:&Data,seq:usize,id:&SessionID){
    emit(d,seq,"permission.asked",json!({"id":format!("perm_{seq}"),"sessionID":id,"action":"read","resources":["note"],"save":[]}));
}
fn form(d:&Data,seq:usize,id:&SessionID){
    emit(d,seq,"form.created",json!({"form":{"id":format!("form_{seq}"),"sessionID":id,"title":"Choose","fields":[]}}));
}
fn same(a:&[(&SessionInfo,Option<char>)],b:&[(&SessionInfo,Option<char>)])->bool{
    a.len()==b.len() && a.iter().zip(b).all(|((a,am),(b,bm))|std::ptr::eq(*a,*b) && am==bm)
}
fn sched()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn fixture(runtime:&tokio::runtime::Runtime,n:usize,seed:usize,mixed:bool)->(Data,Vec<SessionInfo>,SessionInfo,HashSet<String>){
    let data=mk_data(runtime);
    let mut x=seed.wrapping_add(7941) as u64;
    let mut next=||{x=x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);(x>>32) as usize};
    for i in 0..n {
       let z=next();let stamp=match z%71{0=>f64::NAN,1=>-0.0,2=>0.,3=>f64::NEG_INFINITY,4=>f64::INFINITY,_=>(z%1024) as f64};
       data.remember(session(i,stamp,mixed&&i%17==2,mixed&&i%13==3,"loaded"));
    }
    let recent=(0..50).map(|i|{let j= if n>0 && i%3!=0 {next()%n} else {n+i/2};session(j,(next()%64)as f64,mixed&&i%11==2,mixed&&i%7==0,"recent")}).collect();
    let matched=session(if n>4{3}else{n+2},-0.,true,true,"matched");
    let tabs=(0..n.min(7)).map(|i|format!("ses_{i:032x}")).collect();
    (data,recent,matched,tabs)
}
fn run(runtime:&tokio::runtime::Runtime,n:usize,mixed:bool,query:bool,overlap:bool,ask_case:&str,placeholders:usize,no_reply:bool){
    let (data,mut recent,matched,tabs)=fixture(runtime,n,40,mixed);
    if overlap { recent=(0..n.min(50)).map(|i|session(i,1.,false,false,"remote dup")).collect(); }
    if no_reply { recent.clear(); }
    for i in n..n+placeholders {data.set_status(&SessionID(format!("ses_{i:032x}")),opencode_store::SessionStatus::Idle);}

    match ask_case {
        "none"=>{},
        "mixed"=>{
            for i in 0..n.min(5) {let id=SessionID(format!("ses_{i:032x}")); if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
            form(&data,99,&"global".into());
        },
        "global-form"=>form(&data,101,&"global".into()),
        "global-perm"=>perm(&data,102,&"global".into()),
        "unknown"=>perm(&data,103,&"ses_foreign_unknown".into()),
        "first"=>perm(&data,104,&"ses_00000000000000000000000000000000".into()),
        "last"=>perm(&data,105,&SessionID(format!("ses_{:032x}",n.saturating_sub(1)))),
        _=>unreachable!(),
    }
    let curr=Some("ses_00000000000000000000000000000000");
    let m=mixed.then_some(&matched);
    data.read(|state|{
      let aa=old(state,&recent,m,!query,&tabs,curr); let bb=new(state,&recent,m,!query,&tabs,curr);
      let upper=state.loaded_sessions().size_hint().1.unwrap_or(usize::MAX);
      let reply_count=recent.len()+usize::from(m.is_some());

      assert!(same(&aa,&bb)); assert!(state.loaded_sessions().count()==n);
      assert_eq!(state.has_waiting_requests(),ask_case!="none");
      let iterations=if n==0&&no_reply {1_000_000}else if n<=10{20_000}else if n<=100{10_000}else if n<=1000{1000}else if n<=10000{50}else{8};
      let timed=|is_new:bool|->(u64,u64) {
        let begin=sched();let wall=Instant::now();for _ in 0..iterations {let out= if is_new{new(black_box(state),black_box(&recent),m,!query,&tabs,curr)}else{old(black_box(state),black_box(&recent),m,!query,&tabs,curr)};black_box(out);}
        ((sched()-begin)/iterations as u64, (wall.elapsed().as_nanos()/iterations as u128)as u64)
      };
      for k in 0..9 {
          let (a,b,a2)=if k%2==0{(timed(false),timed(true),timed(false))}else{let b=timed(true);(timed(false),b,timed(false))};
          println!("{n},{mixed},{query},{overlap},{ask_case},{placeholders},{no_reply},{upper},{reply_count},{k},{},{},{},{},{},{}",a.0,b.0,a2.0,a.1,b.1,a2.1);
      }
    });
}
fn transitions(runtime:&tokio::runtime::Runtime)->usize {
    let d=mk_data(runtime);
    let root=SessionID("ses_root".into());let child=SessionID("ses_child".into());let glob=SessionID("global".into());
    for (id,parent) in [(root.clone(),None),(child.clone(),Some(root.clone())),(glob.clone(),None)] {
        let mut s=SessionInfo::default();s.id=id;s.parent_id=parent;s.location.directory="/work".into();d.remember(s);
    }
    let tabs=HashSet::from([root.0.clone()]);
    let mut checks=0;
    let mut check=|waiting:bool,mark:Option<char>,gm:Option<char>| {
        d.read(|state|{
            assert_eq!(state.has_waiting_requests(),waiting);
            assert_eq!(attention(state,&root),mark);assert_eq!(attention(state,&child),mark);assert_eq!(attention(state,&glob),gm);
            for only in [true,false] {for curr in [None,Some(root.as_str())] {
                let old=ranked_sessions(state.loaded_sessions().map(|s|(s,attention(state,&s.id))),only,&tabs,curr);
                let new=ranked_open_sessions(state,state.loaded_sessions(),only,&tabs,curr);
                assert!(same(&old,&new));checks+=1;
            }}
        });
    };
    check(false,None,None);
    form(&d,1,&child);check(true,Some('?'),None);
    perm(&d,2,&child);check(true,Some('!'),None);
    emit(&d,3,"permission.replied",json!({"sessionID":child,"requestID":"perm_2","reply":"once"}));check(true,Some('?'),None);
    emit(&d,4,"form.cancelled",json!({"id":"form_1","sessionID":child}));check(false,None,None);
    form(&d,5,&glob);check(true,None,None);
    perm(&d,6,&glob);check(true,None,Some('!'));
    emit(&d,7,"permission.replied",json!({"sessionID":glob,"requestID":"perm_6","reply":"once"}));check(true,None,None);
    emit(&d,8,"form.cancelled",json!({"id":"form_5","sessionID":glob}));check(false,None,None);
    checks
}
fn main(){
 let runtime=tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
 let start=Instant::now();
 let mut checks=transitions(&runtime);
 for n in [0,1,8,9,25,49,50,51,100,256,1024]{
  for seed in 0..8 {
   let (data,recent,matched,tabs)=fixture(&runtime,n,seed,true);
   if seed%3==0 {for i in n..n+256 {data.set_status(&SessionID(format!("ses_{i:032x}")),opencode_store::SessionStatus::Idle);}}
   if seed%2==0{
     for i in 0..n.min(8) {let id=SessionID(format!("ses_{i:032x}"));if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
     form(&data,99,&"global".into());
     if seed%4==0 {perm(&data,103,&"global".into());}
     if seed%4==2 {perm(&data,104,&"ses_foreign_unknown".into());}
   }
   data.read(|state|{
      for query in [false,true]{for m in [None,Some(&matched),recent.get(3),recent.get(9)]{for curr in [None,Some("ses_00000000000000000000000000000003")]{
          assert!(same(&old(state,&recent,m,!query,&tabs,curr),&new(state,&recent,m,!query,&tabs,curr)));
          checks+=1;
      }}}
   });
  }
 }
 eprintln!("parity {checks}, {:?}",start.elapsed());
 // Ordinary cold/warm, both modes, and nonempty global/unknown/first/last.
 for n in [0,10,50] {
   for q in [false,true] {run(&runtime,n,false,q,false,"none",0,false);}
 }
 for case in ["global-form","global-perm","unknown","first","last","mixed"] {
   for n in [10,50] {run(&runtime,n,false,false,true,case,0,false);}
 }
 // Short query path, with actual 50-reply input and nonempty published requests.
 for case in ["last","global-form","global-perm"] {
   run(&runtime,10,false,true,false,case,0,false);
 }
 for q in [false,true] {run(&runtime,50,true,q,false,"mixed",0,false);}
 for n in [0,10] {run(&runtime,n,false,false,false,"none",256,false);}
 for n in [0,10] {run(&runtime,n,false,false,false,"none",0,true);}
 for n in [1000,10000,50000] {
   for q in [false,true] {run(&runtime,n,false,q,false,"none",0,false);}
 }
 for n in [1000,10000] {
   for q in [false,true] {run(&runtime,n,true,q,true,"mixed",0,false);}
 }
}
