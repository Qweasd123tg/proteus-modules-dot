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
        let loops=(200000/count).max(5);
        let bench=|f:fn(&State,&SessionID)->Option<Attention>| {
            let a=sched();for _ in 0..loops{for &id in &ids{black_box(f(black_box(s),black_box(id)));}}
            (sched()-a) as f64/(loops*count) as f64
        };
        for round in 0..7{
            let (a,b,c)=if round%2==0{(bench(old),bench(new),bench(old))}else{let b=bench(new);(bench(old),b,bench(old))};
            println!("{n},{shape},{mode},{round},{a:.4},{b:.4},{c:.4}");
        }
    });
}
fn main(){
    let rt=tokio::runtime::Builder::new_multi_thread().worker_threads(1).enable_all().build().unwrap();
    let start=Instant::now();eprintln!("attention parity {} {:?}",test(&rt),start.elapsed());
    for n in [10,50,1000,50000]{
     for mode in ["idle","global","last","mixed"]{phase(&rt,n,"root",mode);}
    }
    for mode in ["idle","first","mixed"]{phase(&rt,5000,"child",mode);}
}
