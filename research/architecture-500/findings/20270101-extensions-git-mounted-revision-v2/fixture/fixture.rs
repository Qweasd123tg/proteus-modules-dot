#![allow(dead_code)]
extern crate self as proteus_extension;
pub use serde_json::{Value,json};
mod value;
pub use value::ValueExt;
mod ui;
mod model;
mod widgets;
mod frame;
mod old;
mod new;
use frame::SharedTabbedTree;
use model::{Counts,Group,CollapsedSections};
use std::{hint::black_box,sync::Arc,time::Instant};
include!("common.rs");
include!("core_fixture.rs");
struct Projection{rows:Arc<Vec<Value>>,selected:Vec<usize>,counts:Counts}
#[cfg(count_alloc)]
mod alloc {
 use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicI64,Ordering::Relaxed}};
 static LIVE:AtomicI64=AtomicI64::new(0);static PEAK:AtomicI64=AtomicI64::new(0);static CALLS:AtomicI64=AtomicI64::new(0);
 fn add(n:i64){let l=LIVE.fetch_add(n,Relaxed)+n;PEAK.fetch_max(l,Relaxed);}
 struct Counter;
 unsafe impl GlobalAlloc for Counter{
  unsafe fn alloc(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc(l)};if !p.is_null(){CALLS.fetch_add(1,Relaxed);add(l.size() as i64);}p}
  unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc_zeroed(l)};if !p.is_null(){CALLS.fetch_add(1,Relaxed);add(l.size() as i64);}p}
  unsafe fn dealloc(&self,p:*mut u8,l:Layout){add(-(l.size() as i64));unsafe{System.dealloc(p,l)}}
  unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{let q=unsafe{System.realloc(p,l,n)};if !q.is_null(){CALLS.fetch_add(1,Relaxed);add(n as i64-l.size() as i64);}q}
 }
 #[global_allocator]static GLOBAL:Counter=Counter;
 pub fn live()->i64{LIVE.load(Relaxed)}
 pub fn begin()->(i64,i64){let l=live();PEAK.store(l,Relaxed);(l,CALLS.load(Relaxed))}
 pub fn report(b:(i64,i64))->(i64,i64,i64){(live()-b.0,PEAK.load(Relaxed)-b.0,CALLS.load(Relaxed)-b.1)}
}
fn cpu_ns()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn revision(s:&mut Value,index:usize){*s=json!(format!("{:016x}",0x10000+index));}
fn inputs(n:usize,scenario:&str)->(Arc<Value>,Arc<Value>){
 let mut a=core_change_entries(n);let mut b=a.clone();
 match scenario{
  "same"=>{},
  "rev-first"=>revision(&mut b[0]["revision"],0),
  "rev-last"=>revision(&mut b[n-1]["revision"],n-1),
  "rev-dense"=>for (i,row) in b.iter_mut().enumerate(){revision(&mut row["revision"],i);},
  "semantic-first"|"semantic-last"=>{
   let i=if scenario=="semantic-first"{0}else{n-1};
   revision(&mut b[i]["revision"],i);b[i]["added"]=json!(2);
  },
  "reordered"=>{
   revision(&mut b[0]["revision"],0);
   b[0]=Value::Object(b[0].as_object().unwrap().iter().rev().map(|(k,v)|(k.clone(),v.clone())).collect());
  },
  "unknown-status"=>{a[0]["status"]=json!("unknown");b[0]["status"]=json!("unknown");revision(&mut b[0]["revision"],0);},
  "unknown-field"=>{a[0]["future"]=json!(7);b[0]["future"]=json!(7);revision(&mut b[0]["revision"],0);},
  "length"=>{assert!(n>1);b.pop();},
  _=>panic!("unknown scenario")
 }
 let status=|entries:Vec<Value>|Arc::new(json!({"repository":true,"branch":"main","refs_revision":"same","upstream":"origin/main","entries":entries}));
 (status(a),status(b))
}
fn expected(scenario:&str,n:usize,collapsed:bool)->(bool,bool){
 if collapsed&&n>=128{return (true,true);}
 let old=scenario!="same";
 let new=old&&!(n>=128&&matches!(scenario,"rev-first"|"rev-last"|"rev-dense"));
 (old,new)
}
macro_rules! measure{
 ($m:ident,$mode:expr,$a:expr,$b:expr,$g:expr,$c:expr,$p:expr,$r:expr)=>{{
  if $mode=="cpu"{
   let mut state=$m::State::new(Arc::clone($a),$g,$c,$p);
   let mut rebuilds=0usize;let mut rebuilt_slots=0usize;
   let t=Instant::now();let cpu=cpu_ns();
   for i in 0..$r{
    let next=if i%2==0{$b}else{$a};
    let (rebuilt,slots)=state.step(Arc::clone(black_box(next)),$p);
    rebuilds+=usize::from(rebuilt);if rebuilt{rebuilt_slots+=slots;}
   }
   let cpu=cpu_ns()-cpu;let wall=t.elapsed().as_nanos();
   black_box(&state);
   println!("cpu={cpu} wall={wall} repeats={} rebuilds={rebuilds} rebuilt_slots={rebuilt_slots}",$r);
  }else if $mode=="memory"{
   #[cfg(count_alloc)]{
    let base=alloc::live();
    let mut state=$m::State::new(Arc::clone($a),$g,$c,$p);
    let initial=alloc::live()-base;let q=alloc::begin();
    let (rebuilt,slots)=state.step(Arc::clone($b),$p);
    black_box(&state);let (delta,peak,calls)=alloc::report(q);
    let retained=alloc::live()-base;drop(state);let dropped=alloc::live()-base;
    assert_eq!(dropped,0);
    println!("initial={initial} retained={retained} live_delta={delta} peak_over_mounted={peak} phase_calls={calls} rebuilds={} rebuilt_slots={} dropped={dropped}",usize::from(rebuilt),if rebuilt{slots}else{0});
   }
   #[cfg(not(count_alloc))]panic!("Counting only");
  }else{panic!("mode")}
 }}
}
fn main(){
 let a:Vec<String>=std::env::args().collect();
 let mode=&a[1];let variant=&a[2];let n:usize=a[3].parse().unwrap();assert!((1..=1000).contains(&n));
 let scenario=&a[4];let group=match a[5].as_str(){"status"=>Group::Status,"staging"=>Group::Staging,_=>panic!("group")};
 let collapsed=match a[6].as_str(){"open"=>false,"closed"=>true,_=>panic!("collapsed")};
 let pick=match a[7].as_str(){"none"=>None,"pick"=>Some(PanelSelection{row:Some("staged:src/file-0000.rs".into()),history:false}),_=>panic!("pick")};
 let repeats:usize=a[8].parse().unwrap();assert!(repeats>0);
 let c:CollapsedSections=[collapsed;5];
 let (before,after)=inputs(n,scenario);
 if mode=="parity"{
  let mut x=old::State::new(Arc::clone(&before),group,c,pick.as_ref());
  let mut y=new::State::new(Arc::clone(&before),group,c,pick.as_ref());
  let first_x=x.frame();let first_y=y.frame();
  let first=serde_json::to_vec(&first_x).unwrap();assert_eq!(first,serde_json::to_vec(&first_y).unwrap());
  let (bx,sx)=x.step(Arc::clone(&after),pick.as_ref());let (by,sy)=y.step(Arc::clone(&after),pick.as_ref());
  assert_eq!((bx,by),expected(scenario,n,collapsed));assert_eq!(sx,sy);
  assert!(Arc::ptr_eq(x.snapshot(),&after)&&Arc::ptr_eq(y.snapshot(),&after));
  assert_eq!(x.counts(),y.counts());assert_eq!(x.suggestion(),y.suggestion());
  let xx=x.frame();let yy=y.frame();
  assert_eq!(xx.selected,yy.selected);
  let bytes=serde_json::to_vec(&xx).unwrap();assert_eq!(bytes,serde_json::to_vec(&yy).unwrap());
  let same=frame::same(&first_x,&xx);assert_eq!(same,frame::same(&first_y,&yy));assert_eq!(same,first==bytes);
  assert!(bytes.len()<16*1024*1024);
  if scenario.starts_with("rev-")||scenario=="same"{assert!(same);}
  let old_rebuilt=usize::from(bx);let new_rebuilt=usize::from(by);
  let menus=xx.rows.iter().filter(|r|r.get("menu").is_some()).count();
  println!("parity rows={n} root_bytes={} slots={sx} menu_rows={menus} same_wire={} old_rebuilt={old_rebuilt} new_rebuilt={new_rebuilt}",bytes.len(),usize::from(same));
  return;
 }
 match variant.as_str(){"old"=>measure!(old,mode,&before,&after,group,c,pick.as_ref(),repeats),"new"=>measure!(new,mode,&before,&after,group,c,pick.as_ref(),repeats),_=>panic!("variant")}
}
