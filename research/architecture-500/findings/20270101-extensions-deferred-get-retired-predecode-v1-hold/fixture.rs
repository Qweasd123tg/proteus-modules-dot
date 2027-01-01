#![allow(dead_code,unused_imports,unexpected_cfgs)]
mod encoded_byte_budget;
mod encoded_json_string;
mod http_worker;
mod decoder;
mod account;
mod old;
mod new;
mod transport;
mod loopback;
use anyhow::Result;
use serde_json::{Value,json};
use std::{cell::Cell,hint::black_box,sync::atomic::{AtomicBool,Ordering},time::Instant};

const FILE_CAP:usize=512*1024;
const BODY_CAP:usize=10*1024*1024;
fn file_source(name:&str,n:usize)->String {
 assert!(n<=FILE_CAP);
 let mut out=String::with_capacity(n);
 let unit=match name {
  "file-plain"=>"fn source_123() { value + 1 } // ascii ",
  "file-escaped"=>"let path = \"abc\\\\def\";\n",
  "file-unicode"=>"雪 é résultat 🐾\n",
  _=>panic!("file style")
 };
 while out.len()+unit.len()<=n{out.push_str(unit);}
 out.extend(std::iter::repeat_n('x',n-out.len()));out
}
fn random_value(mut seed:u64)->Value{
 fn next(s:&mut u64)->u64{*s^=*s<<13;*s^=*s>>7;*s^=*s<<17;*s}
 fn node(s:&mut u64,depth:usize)->Value{
  match next(s)%if depth<5{7}else{5}{
   0=>Value::Null,1=>json!(next(s)%2==0),2=>json!(next(s) as i64),
   3=>json!(format!("entry-{}-雪\n\\\"",next(s))),4=>json!((next(s)%999999) as f64/7.0),
   5=>Value::Array((0..(next(s)%5)).map(|_|node(s,depth+1)).collect()),
   _=>Value::Object((0..(next(s)%5)).map(|i|(format!("k{i}"),node(s,depth+1))).collect())
  }
 }
 node(&mut seed,0)
}
pub(crate) fn wire(name:&str,n:usize)->Vec<u8>{
 let bytes=match name{
  "tiny"=>b"{}".to_vec(),
  "scalar"=>b"null".to_vec(),
  "file-plain"|"file-escaped"|"file-unicode"=>{let text=file_source(name,n);serde_json::to_vec(&json!({"path":"wide.rs","size":text.len(),"kind":"text","text":text})).unwrap()},
  "listing"=>{
   assert!(n<=1000);
   let entries:Vec<_>=(0..n).map(|i|{let name=format!("file-{i:04}-{}.rs","x".repeat(if n>16{96}else{2}));json!({"name":name,"path":format!("src/{name}"),"kind":if i%19==0{"symlink"}else if i%31==0{"special"}else{"file"}})}).collect();
   serde_json::to_vec(&json!({"path":"src","entries":entries,"truncated":false})).unwrap()
  }
  "random"=>serde_json::to_vec(&random_value(n.max(1) as u64)).unwrap(),
  "duplicate"=>br#"{"text":"first","text":"last","v":1.25}"#.to_vec(),
  "malformed-early"=>b"{bad".to_vec(),
  "malformed-late"=>{let mut b=wire("file-escaped",n);b.pop();b},
  "trailing"=>{let mut b=wire("file-plain",n);b.push(b'x');b},
  "deep"=>format!("{}0{}","[".repeat(130),"]".repeat(130)).into_bytes(),
  "bad-number"=>b"{\"x\":1e999}".to_vec(),
  "lossy"|"strict"=>b"{\"text\":\"\xff\"}".to_vec(),
  "limit"|"limit-equal"=>{let mut b=vec![b' ';BODY_CAP+usize::from(name=="limit")];b[..2].copy_from_slice(b"{}");b},
  _=>panic!("case {name}")
 };
 if !matches!(name,"limit"|"limit-equal"){assert!(bytes.len()<BODY_CAP);}bytes
}
fn mime(name:&str)->&str{if name=="lossy"{"text/plain"}else{"application/json"}}
enum Input{Text(String),Body(ureq::Body)}
impl Input{
 fn prepare(bytes:&[u8],name:&str,body:bool)->Self{
  if body{Self::Body(ureq::Body::builder().mime_type(mime(name)).data(bytes.to_vec()))}
  else{Self::Text(String::from_utf8(bytes.to_vec()).expect("text-phase UTF-8 input"))}
 }
 fn read(self)->Result<String>{
  match self{Self::Text(s)=>Ok(s),Self::Body(mut b)=>Ok(b.read_to_string()?)}
 }
}
struct Prepared{input:Input,owner:AtomicBool}
fn prepare(bytes:&[u8],name:&str,body:bool,retirement:u8)->Prepared{
 Prepared{input:Input::prepare(bytes,name,body),owner:AtomicBool::new(retirement==1)}
}
fn direct<const NEW:bool,const RETIRE:u8>(p:Prepared)->(bool,Result<(Value,usize)>){
 let Prepared{input,owner}=p;let owner=black_box(&owner);
 let decode=|body|{let value=decoder::decode_json(body);if RETIRE==2{owner.store(true,Ordering::Release);}value};
 let charge=|value:&Value|{let result=account::response_bytes(value);if RETIRE==3{owner.store(true,Ordering::Release);}result};
 let result=if NEW{new::phase(move||input.read(),decode,charge,owner)}
   else{old::phase(move||input.read(),decode,charge,owner)};
 (owner.load(Ordering::Acquire),result)
}
#[derive(Debug,PartialEq,Eq)]
struct Observed{retired:bool,decoded:u32,charged:u32,visible:Option<Result<(Vec<u8>,usize),String>>,internal:String}
fn check(new:bool,p:Prepared,retirement:u8)->Observed{
 let Prepared{input,owner}=p;let owner=black_box(&owner);
 let decoded=Cell::new(0);let account_calls=Cell::new(0);
 let decode=|body|{decoded.set(decoded.get()+1);let value=decoder::decode_json(body);if retirement==2{owner.store(true,Ordering::Release);}value};
 let charge=|value:&Value|{account_calls.set(account_calls.get()+1);let result=account::response_bytes(value);if retirement==3{owner.store(true,Ordering::Release);}result};
 let result=if new{new::phase(move||input.read(),decode,charge,owner)}else{old::phase(move||input.read(),decode,charge,owner)};
 let retired=owner.load(Ordering::Acquire);
 let internal=match &result{Ok(_)=>"ok".into(),Err(e)=>format!("{e:#}")};
 // The actual Slot suppression checks the same irreversible flag after
 // the closure. Compare visible outcomes, not an abandoned private error.
 let visible=if retired{None}else{Some(result.map(|(value,n)|{
  let bytes=serde_json::to_vec(&value).unwrap();assert_eq!(bytes.len(),n);(bytes,n)
 }).map_err(|e|format!("{e:#}")))};
 Observed{retired,decoded:decoded.get(),charged:account_calls.get(),visible,internal}
}
fn parity_bytes(bytes:&[u8],name:&str,body:bool,retirement:u8)->(Observed,Observed){
 let a=check(false,prepare(bytes,name,body,retirement),retirement);let b=check(true,prepare(bytes,name,body,retirement),retirement);
 assert_eq!(a.retired,b.retired);assert_eq!(a.visible,b.visible);assert_eq!(a.charged,b.charged);
 if retirement==1{assert_eq!(b.decoded,0);assert_eq!(a.charged,0);assert!(a.retired);}
 else{assert_eq!(a,b);}
 (a,b)
}
fn parity(name:&str,n:usize,body:bool,retirement:u8){
 if name=="random-suite"{
  let mut digest=0_u64;for seed in 1..=128 {
   let mut bytes=wire("random",seed);
   for malformed in [false,true] {
    if malformed {bytes.push(b'x');}
    let (a,b)=parity_bytes(&bytes,"random",body,retirement);
    digest=digest.wrapping_mul(131).wrapping_add(u64::from(a.decoded+b.decoded+a.charged+b.charged));
   }
  }
  println!("parity random_cases=256 digest={digest}");return
 }
 let wire=wire(name,n);
 let (a,b)=parity_bytes(&wire,name,body,retirement);
 println!("parity source={} retired={} old_decode={} new_decode={} account={} visible={}",wire.len(),u8::from(a.retired),a.decoded,b.decoded,a.charged,u8::from(a.visible.is_some()));
}

#[cfg(not(count_alloc))]
#[global_allocator]static SYSTEM:std::alloc::System=std::alloc::System;
#[cfg(count_alloc)]
mod alloc{
 use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicI64,AtomicU64,Ordering::Relaxed}};
 static LIVE:AtomicI64=AtomicI64::new(0);static PEAK:AtomicI64=AtomicI64::new(0);static CALLS:AtomicU64=AtomicU64::new(0);static REQUESTED:AtomicU64=AtomicU64::new(0);
 fn add(delta:i64,n:usize){let live=LIVE.fetch_add(delta,Relaxed)+delta;PEAK.fetch_max(live,Relaxed);CALLS.fetch_add(1,Relaxed);REQUESTED.fetch_add(n as u64,Relaxed);}
 struct Counter;
 unsafe impl GlobalAlloc for Counter {
  unsafe fn alloc(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc(l)};if !p.is_null(){add(l.size()as i64,l.size());}p}
  unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc_zeroed(l)};if !p.is_null(){add(l.size()as i64,l.size());}p}
  unsafe fn dealloc(&self,p:*mut u8,l:Layout){LIVE.fetch_sub(l.size()as i64,Relaxed);unsafe{System.dealloc(p,l)}}
  unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{let q=unsafe{System.realloc(p,l,n)};if !q.is_null(){add(n as i64-l.size()as i64,n);}q}
 }
 #[global_allocator]static GLOBAL:Counter=Counter;
 pub fn live()->i64{LIVE.load(Relaxed)}
 pub fn begin()->(i64,u64,u64){let l=live();PEAK.store(l,Relaxed);(l,CALLS.load(Relaxed),REQUESTED.load(Relaxed))}
 pub fn report(b:(i64,u64,u64))->(i64,i64,u64,u64){(live()-b.0,PEAK.load(Relaxed)-b.0,CALLS.load(Relaxed)-b.1,REQUESTED.load(Relaxed)-b.2)}
}
fn cpu_ns()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn timing<const NEW:bool,const RETIRE:u8>(raw:&[u8],name:&str,body:bool,reps:usize){
 assert!(reps>0&&reps<=200_000);
 let expected=direct::<NEW,RETIRE>(prepare(raw,name,body,RETIRE));let expect_retired=expected.0;let expect_ok=expected.1.is_ok();drop(expected);
 // Bound prepared raw inputs and simultaneously retained successful Value
 // results; output drop deliberately outside the measured interval.
 let batch_cap=(32*1024*1024/(raw.len().saturating_mul(8).max(4096))).clamp(1,8192);
 let mut total_cpu=0;let mut total_wall=0u128;let mut successful=0;let mut retired=0;let mut output_bytes=0;
 let mut left=reps;
 while left!=0{
  let count=left.min(batch_cap);
  let inputs:Vec<_>=(0..count).map(|_|prepare(raw,name,body,RETIRE)).collect();
  let mut outputs=Vec::with_capacity(count);
  let start=Instant::now();let cpu=cpu_ns();
  for p in inputs {outputs.push(black_box(direct::<NEW,RETIRE>(black_box(p))));}
  total_cpu+=cpu_ns()-cpu;total_wall+=start.elapsed().as_nanos();
  for (gone,result) in &outputs {assert_eq!(*gone,expect_retired);assert_eq!(result.is_ok(),expect_ok);retired+=usize::from(*gone);if let Ok((_,bytes))=result{successful+=1;output_bytes+=*bytes;}}
  drop(outputs);left-=count;
 }
 println!("cpu={} wall={} repeats={} source={} retired={} successful={} bytes={}",total_cpu,total_wall,reps,raw.len(),retired,successful,output_bytes);
}
#[cfg(count_alloc)]
fn memory<const NEW:bool,const RETIRE:u8>(raw:&[u8],name:&str,body:bool){
 let idle=alloc::live();let p=prepare(raw,name,body,RETIRE);let before=alloc::begin();
 let outcome=direct::<NEW,RETIRE>(black_box(p));let (live,peak,calls,requested)=alloc::report(before);
 let retired=outcome.0;let ok=outcome.1.is_ok();let bytes=outcome.1.as_ref().map(|x|x.1).unwrap_or(0);
 drop(outcome);let after=alloc::live()-idle;assert_eq!(after,0);
 println!("memory source={} retired={} successful={} bytes={} prepared={} live_delta={} peak={} requests={} requested={} after_drop={}",raw.len(),u8::from(retired),u8::from(ok),bytes,before.0-idle,live,peak,calls,requested,after);
}
macro_rules! dispatch{
 ($f:ident,$new:expr,$ret:expr,$($args:expr),*)=>{match($new,$ret){
  (false,0)=>$f::<false,0>($($args),*),(false,1)=>$f::<false,1>($($args),*),(false,2)=>$f::<false,2>($($args),*),(false,3)=>$f::<false,3>($($args),*),
  (true,0)=>$f::<true,0>($($args),*),(true,1)=>$f::<true,1>($($args),*),(true,2)=>$f::<true,2>($($args),*),(true,3)=>$f::<true,3>($($args),*),
  _=>panic!("retirement")
 }}
}
fn main(){
 let a:Vec<String>=std::env::args().collect();
 if a.len()==2&&a[1]=="loopback"{loopback::verify();return}
 assert_eq!(a.len(),8);
 let mode=&a[1];let new=match a[2].as_str(){"old"=>false,"new"=>true,_=>panic!("variant")};
 let name=&a[3];let n:usize=a[4].parse().unwrap();let body=match a[5].as_str(){"text"=>false,"body"=>true,_=>panic!("input")};let retire:u8=a[6].parse().unwrap();let reps:usize=a[7].parse().unwrap();assert!(retire<=3);
 if mode=="parity"{assert_eq!(reps,1);parity(name,n,body,retire);return}
 let raw=wire(name,n);
 match mode.as_str(){
  "cpu"=>{assert!(!cfg!(count_alloc));dispatch!(timing,new,retire,&raw,name,body,reps);}
  #[cfg(count_alloc)] "memory"=>{assert_eq!(reps,1);dispatch!(memory,new,retire,&raw,name,body);}
  _=>panic!("mode")
 }
}
