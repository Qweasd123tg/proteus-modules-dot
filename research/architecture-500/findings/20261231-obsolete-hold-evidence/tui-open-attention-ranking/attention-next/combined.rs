mod attention {
use opencode_api::generated::*;
use opencode_api::{client::Client,memory::Memory};
use opencode_store::{State,Data,Options};
use serde_json::json;
use std::{sync::Arc,time::Instant};
use std::hint::black_box;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Attention {
    Permission,
    Question,
}

#[inline(never)]
fn old(state: &State, session: &SessionID) -> Option<Attention> {
    let root = state.root(session);
    family_attention(state, root, state.family(root))
}

#[inline(never)]
fn new(state: &State, session: &SessionID) -> Option<Attention> {
    if !state.has_waiting_requests() {
        return None;
    }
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

fn mk_data(rt:&tokio::runtime::Runtime)->Data {
    Data::new(Client::with_transport("http://localhost:4096",Arc::new(Memory::new(vec![]))).unwrap(),
    Options{directory:"/work".into(), ..Default::default()},rt.handle().clone(),||Ok(()))
}
fn id(i:usize)->SessionID {format!("ses_{i:032x}").into()}
fn row(i:usize,parent:Option<SessionID>)->SessionInfo {
    SessionInfo {id:id(i),parent_id:parent,project_id:"proj_a".into(),
        location:LocationPublicRef{directory:"/work".into()}, ..Default::default()}
}
fn emit(data:&Data,i:usize,ty:&str,body:serde_json::Value){
    data.apply([serde_json::from_value::<V2Event>(json!({"id":format!("evt_{i}"),"created":i,
        "type":ty,"location":{"directory":"/work"},"data":body})).unwrap()]);
}
fn permit(data:&Data,seq:usize,owner:&str,key:&str){
    emit(data,seq,"permission.asked",json!({"id":key,"sessionID":owner,"action":"read","resources":["a"],"save":[]}));
}
fn form(data:&Data,seq:usize,owner:&str,key:&str){
    emit(data,seq,"form.created",json!({"form":{"id":key,"sessionID":owner,"title":"Choose","fields":[]}}));
}
fn fixture(rt:&tokio::runtime::Runtime,n:usize,shape:&str)->Data {
    let d=mk_data(rt);
    for i in 0..n{
        let p=if shape=="child" && i%5!=0 {Some(id(i/5*5))}else{None};
        d.remember(row(i,p));
    }
    d
}
fn test(rt:&tokio::runtime::Runtime)->usize{
    let mut checks=0;
    for n in [1,12,100,500] {
     let d=fixture(rt,n,"child");
     // Two unknown parents and one actual cycle; these are tolerated by root's existing policy.
     d.remember(row(n,Some(id(n+1)))); d.remember(row(n+2,Some(id(n+3)))); d.remember(row(n+3,Some(id(n+2))));
     let ids=(0..n+4).map(id).chain([SessionID("global".into()),SessionID("unknown".into())]).collect::<Vec<_>>();
     let mut check=|waiting:bool|d.read(|s|{
        assert_eq!(s.has_waiting_requests(),waiting);
        for i in &ids {assert_eq!(old(s,i),new(s,i));checks+=1;}
     });
     check(false);
     form(&d,1,id(n.min(3)-1).as_str(),"form1");check(true);
     permit(&d,2,id(n.min(3)-1).as_str(),"perm1");check(true);
     d.read(|s|assert_eq!(new(s,&id(0)),Some(Attention::Permission)));
     emit(&d,3,"permission.replied",json!({"sessionID":id(n.min(3)-1),"requestID":"perm1","reply":"once"}));check(true);
     d.read(|s|assert_eq!(new(s,&id(0)),Some(Attention::Question)));
     emit(&d,4,"form.cancelled",json!({"sessionID":id(n.min(3)-1),"id":"form1"}));check(false);
     form(&d,5,"global","global-form");check(true); d.read(|s|assert_eq!(new(s,&"global".into()),None));
     emit(&d,6,"form.cancelled",json!({"sessionID":"global","id":"global-form"}));check(false);
     permit(&d,7,"unknown","foreign");check(true); d.read(|s|assert_eq!(new(s,&"unknown".into()),Some(Attention::Permission)));
     emit(&d,8,"permission.replied",json!({"sessionID":"unknown","requestID":"foreign","reply":"once"}));check(false);
     permit(&d,9,id(n+1).as_str(),"unloaded-parent");check(true); d.read(|s|assert_eq!(new(s,&id(n)),Some(Attention::Permission)));
     permit(&d,10,id(n+2).as_str(),"cycle");check(true);
    }
    checks
}
fn sched()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn phase(rt:&tokio::runtime::Runtime,n:usize,shape:&str,mode:&str){
    let d=fixture(rt,n,shape);
    match mode {
        "idle"=>{},
        "global"=>form(&d,1,"global","form"),
        "first"=>permit(&d,1,id(0).as_str(),"p"),
        "last"=>form(&d,1,id(n-1).as_str(),"q"),
        "mixed"=>{for i in 0..n.min(16){if i%2==0{permit(&d,i+1,id(i).as_str(),&format!("p{i}"));}else{form(&d,i+1,id(i).as_str(),&format!("f{i}"));}}},
        _=>panic!(),
    }
    d.read(|s|{
        let ids=s.loaded_sessions().filter(|r|r.parent_id.is_none()).map(|r|&r.id).collect::<Vec<_>>();
        for i in &ids{assert_eq!(old(s,i),new(s,i));}
        let count=ids.len().max(1);
        let slow_loops=(500000/count).max(5);
        let fast_loops=if mode=="idle" {(15000000/count).max(50)}else{slow_loops};
        let bench=|f:fn(&State,&SessionID)->Option<Attention>,loops:usize| {
            let a=sched();let wall=Instant::now();for _ in 0..loops{for &id in &ids{black_box(f(black_box(s),black_box(id)));}}
            let divisor=(loops*count) as f64;
            ((sched()-a) as f64/divisor,wall.elapsed().as_nanos()as f64/divisor)
        };
        for round in 0..9{
            let (a,b,c)=if round%2==0{(bench(old,slow_loops),bench(new,fast_loops),bench(old,slow_loops))}else{let b=bench(new,fast_loops);(bench(old,slow_loops),b,bench(old,slow_loops))};
            println!("{n},{shape},{mode},{round},{:.4},{:.4},{:.4},{:.4},{:.4},{:.4}",a.0,b.0,c.0,a.1,b.1,c.1);
        }
    });
}
pub fn main(){
    let rt=tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
    let start=Instant::now();eprintln!("attention parity {} {:?}",test(&rt),start.elapsed());
    for n in [10,50,1000,50000]{
     phase(&rt,n,"root","idle");
     if n<=50 {for mode in ["global","last","mixed"]{phase(&rt,n,"root",mode);}}
    }
    phase(&rt,5000,"child","mixed");
}

}
mod sparse {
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

/// Loaded session records are already unique. Only replies need a duplicate
/// table, so the recent picker doesn't build another index of every loaded ID.
/// A cached row shadows a reply only if that cached row itself qualifies.
fn open_session_rows<'a>(
    store: &'a opencode_store::State,
    recent: &'a [SessionInfo],
    matched: Option<&'a SessionInfo>,
) -> impl Iterator<Item = &'a SessionInfo> {
    let eligible = move |session: &SessionInfo| {
        let exact = Some(&session.id) == matched.map(|matched| &matched.id);
        exact || (session.parent_id.is_none() && session.time.archived.is_none())
    };
    let mut seen_reply = HashSet::new();
    let cached = store.loaded_sessions().filter(move |session| eligible(session));
    let replies = recent.iter().chain(matched).filter(move |session| {
        eligible(session) && !store.session(&session.id).is_some_and(eligible) && seen_reply.insert(&session.id)
    });
    cached.chain(replies)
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
    ranked_sessions(open_session_rows(store,recent,matched).map(|session| (session, attention(store, &session.id))),only,tabs,current)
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
fn run(runtime:&tokio::runtime::Runtime,n:usize,mixed:bool,query:bool,overlap:bool,asks:bool){
    let (data,mut recent,matched,tabs)=fixture(runtime,n,40,mixed);
    if overlap { recent=(0..n.min(50)).map(|i|session(i,1.,false,false,"remote dup")).collect(); }
    if asks {
        for i in 0..n.min(5) {let id=SessionID(format!("ses_{i:032x}")); if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
        form(&data,99,&"global".into());
    }
    let curr=Some("ses_00000000000000000000000000000000");
    let m=mixed.then_some(&matched);
    data.read(|state|{
      let aa=old(state,&recent,m,!query,&tabs,curr); let bb=new(state,&recent,m,!query,&tabs,curr);
      assert!(same(&aa,&bb)); assert!(state.loaded_sessions().count()==n);
      let iterations=if n<=100 {4000} else if n<=1000{200}else if n<=10000{30}else{3};
      let timed=|is_new:bool|->(u64,u64) {
        let begin=sched();let wall=Instant::now();for _ in 0..iterations {let out= if is_new{new(black_box(state),black_box(&recent),m,!query,&tabs,curr)}else{old(black_box(state),black_box(&recent),m,!query,&tabs,curr)};black_box(out);}
        ((sched()-begin)/iterations as u64, (wall.elapsed().as_nanos()/iterations as u128)as u64)
      };
      for k in 0..9 {
          let (a,b,a2)=if k%2==0{(timed(false),timed(true),timed(false))}else{let b=timed(true);(timed(false),b,timed(false))};
          println!("{n},{mixed},{query},{overlap},{asks},{k},{},{},{},{},{},{}",a.0,b.0,a2.0,a.1,b.1,a2.1);
      }
    });
}
pub fn main(){
 let runtime=tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
 let start=Instant::now();
 let mut checks=0;
 for n in [0,1,8,9,25,50,51,100,256,1024]{
  for seed in 0..8 {
   let (data,recent,matched,tabs)=fixture(&runtime,n,seed,true);
   if seed%2==0{
     for i in 0..n.min(8) {let id=SessionID(format!("ses_{i:032x}"));if i%2==0{perm(&data,i+1,&id)}else{form(&data,i+1,&id)}}
     form(&data,99,&"global".into());
   }
   data.read(|state|{
      for query in [false,true]{for m in [None,Some(&matched),recent.get(3),recent.get(9)]{for curr in [None,Some("ses_00000000000000000000000000000003")]{
          let a=old_rows(state,&recent,m).collect::<Vec<_>>();let b=open_session_rows(state,&recent,m).collect::<Vec<_>>();
          assert_eq!(a.len(),b.len()); assert!(a.iter().zip(b).all(|(a,b)|std::ptr::eq(*a,b)));
          assert!(same(&old(state,&recent,m,!query,&tabs,curr),&new(state,&recent,m,!query,&tabs,curr)));
          checks+=1;
      }}}
   });
  }
 }
 eprintln!("parity {checks}, {:?}",start.elapsed());
 for n in [0,10,50,1000,10000] {
   for q in [false,true] {
      if n<=50 {run(&runtime,n,false,q,false,false);}
      run(&runtime,n,true,q,true,true);
   }
 }
}

}
fn main(){match std::env::args().nth(1).as_deref(){Some("attention")=>attention::main(),Some("sparse")=>sparse::main(),_=>panic!("mode")}}
