mod format;
mod cache;
use cache::{Cache,Presentation};
use gpui_shared_string::SharedString;
use proteus_contracts::app_protocol::{AppApprovalRequest,AppPendingRequests};
use proteus_contracts::domain::ToolCall;
use std::sync::Arc;
use std::hint::black_box;
use std::time::Instant;
const PREVIEW_LINES:usize=24;
const PREVIEW_CHARS:usize=6000;
fn pending(text:String)->Arc<AppPendingRequests>{
 let p=AppApprovalRequest::new("approval".into(),ToolCall::new("call-id","shell",serde_json::json!({"command":text})),"/fixture".into(),String::new(),None);
 let mut r=AppPendingRequests::new(uuid::Uuid::from_u128(1),"stream".into());r.approvals.push(p);r.into()
}
fn text(p:&AppPendingRequests,i:usize)->&str {p.approvals[i].call.args["command"].as_str().unwrap()}
fn ordinary(s:&str)->(SharedString,Option<SharedString>){
 let truncated=s.len()>PREVIEW_CHARS||s.lines().count()>PREVIEW_LINES;
 let preview=format::clip_block(s,PREVIEW_LINES,PREVIEW_CHARS).into();
 let full=truncated.then(||s.into());(preview,full)
}
fn old(p:&Arc<AppPendingRequests>)->(SharedString,Option<SharedString>){ordinary(text(p,0))}
fn new(p:&Arc<AppPendingRequests>,c:&mut Option<Cache>)->(SharedString,Option<SharedString>){
 let s=text(p,0);
 if s.len()>64*1024 {
   if !c.as_ref().is_some_and(|c|c.matches(p,0)){*c=Some(Cache::new(p,0,s));}
   let Presentation{full,preview}=c.as_ref().unwrap().body();(preview,Some(full))
 }else { if c.is_some(){*c=None;}ordinary(s)}
}
fn run(a:&Arc<AppPendingRequests>,b:&Arc<AppPendingRequests>,reps:usize,refresh:usize,opt:bool)->u128 {
 let mut c=None;let mut last=None;let start=Instant::now();
 for i in 0..reps {
  let p=if (i/refresh)%2==0 {a}else{b};
  let next=if opt{new(black_box(p),&mut c)}else{old(black_box(p))};
  black_box(&next);last=Some(next);
 }
 black_box(last);
 start.elapsed().as_nanos()
}
fn main(){
 for n in [128,6000,65536,65537,262144,1048576,4194304] {
  let a=pending("x".repeat(n));let b=pending("y".repeat(n));let reps=(64_000_000/n).clamp(100,25000);
  for refresh in [1,30,usize::MAX] {
   let mut c=None;
   for p in [&a,&a,&b,&b,&a] {let x=old(p);let y=new(p,&mut c);assert_eq!(x,y);}
   for pair in 0..9 {let mut out=[0;3];for i in 0..3 {let k=(i+pair)%3;out[k]=run(&a,&b,reps,refresh,k==2);}
   println!("{n},{refresh},{pair},{reps},{},{},{}",out[0],out[1],out[2]);}
  }
 }
}
