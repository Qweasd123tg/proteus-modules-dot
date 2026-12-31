use serde::Deserialize;
use std::{sync::Arc, hint::black_box,fmt};
use gpui_shared_string::SharedString;
include!("types.rs");
include!("adaptive.rs");
#[derive(Clone,Copy,Debug,Default,Deserialize,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
enum Direction{#[default]Column,Row}
#[derive(Clone,Copy,Debug,Default,Deserialize,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
enum Gap{None,#[default]Small,Medium,Large}
fn pss()->u64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
fn hwm()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find(|x|x.starts_with("VmHWM:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
macro_rules! run{($mode:ident,$n:expr,$b:expr,$kind:expr,$mount:expr,$convert:expr,$isshared:expr)=>{
 let wire=std::fs::read(format!("w-node-text/{}-{}-{}.json",$n,$b,$kind)).unwrap();
 let before=pss();let t=cpu();let Incoming::View{root:Node::Stack{children:nodes,..},..}= (if std::env::var_os("VALUE").is_some(){serde_json::from_value::<Incoming>(serde_json::from_slice(&wire).unwrap()).unwrap()}else{serde_json::from_str::<Incoming>(std::str::from_utf8(&wire).unwrap()).unwrap()}) else{panic!("bad envelope")};let parse=(cpu()-t)as f64/1000.;let parsed=pss();let unmounted_peak=hwm();
 let shared=nodes.iter().filter(|node|{let Node::Text{text,..}=node else{unreachable!()}; ($isshared)(text)}).count();
 let bytes=nodes.iter().map(|node|{let Node::Text{text,..}=node else{unreachable!()};text.len()}).sum::<usize>();
 let(mut mounted,mut peak,mut paint,mut frame)=(0,0,0.,0.);
 if $mount{
  let t=cpu();let painted=nodes.iter().map(|node|{let Node::Text{text,..}=node else{unreachable!()};($convert)(text)}).collect::<Vec<_>>();paint=(cpu()-t)as f64/1000.;mounted=pss();peak=hwm();
  let t=cpu();for _ in 0..30{let next=nodes.iter().map(|node|{let Node::Text{text,..}=node else{unreachable!()};($convert)(text)}).collect::<Vec<_>>();black_box(next);}frame=(cpu()-t)as f64/1000./30.;
  for(node,p)in nodes.iter().zip(&painted){let Node::Text{text,..}=node else{unreachable!()};assert_eq!(p.as_str(),&**text);}black_box(&painted);
 }
 println!("{} n{} {} {} bytes{} shared{} base{} parsed{} unmounted_peak{} mounted{} peak{} parse_us{:.3} mount_us{:.3} frame_us{:.3}",stringify!($mode),$n,$b,$kind,bytes,shared,before,parsed,unmounted_peak,mounted,peak,parse,paint,frame);
 black_box((&wire,&nodes));
}}
macro_rules! phase {
 ($ity:ty,$n:ident,$wire:expr,$value:expr,$path:expr) => {{
   if $path=="value" {let v=$value.clone();let t=cpu();let parsed:$ity=serde_json::from_value(v).unwrap();let dt=cpu()-t;black_box(parsed);dt}
   else {let t=cpu();let parsed:$ity=serde_json::from_str($wire).unwrap();let dt=cpu()-t;black_box(parsed);dt}
 }}
}
mod old{use super::*;include!("old.rs");pub fn bench(n:usize,b:usize,k:&str,m:bool){run!(old,n,b,k,m,|s:&String|SharedString::from(s.as_str()),|_:&String|false);}
pub fn phase(raw:&str,v:&serde_json::Value,path:&str)->u64{phase!(Incoming, data,raw,v,path)}
}
mod new{use super::*;include!("new.rs");pub fn bench(n:usize,b:usize,k:&str,m:bool){run!(new,n,b,k,m,|s:&TextSource|match s{TextSource::Owned(s)=>SharedString::from(s.as_str()),TextSource::Shared(s)=>SharedString::from(s.clone())},|s:&TextSource|matches!(s,TextSource::Shared(_)));}
pub fn phase(raw:&str,v:&serde_json::Value,path:&str)->u64{phase!(Incoming,data,raw,v,path)}
}
fn paired(n:usize,b:usize,k:&str,path:&str){
 let raw=std::fs::read_to_string(format!("w-node-text/{n}-{b}-{k}.json")).unwrap();let v:serde_json::Value=serde_json::from_str(&raw).unwrap();
 for _ in 0..5{old::phase(&raw,&v,path);new::phase(&raw,&v,path);}
 let count=if raw.len()>1_000_000{12}else{80};
 let mut olda=Vec::new();let mut oldb=Vec::new();let mut new=Vec::new();
 for i in 0..count{if i%2==0{olda.push(old::phase(&raw,&v,path));oldb.push(old::phase(&raw,&v,path));new.push(new::phase(&raw,&v,path));}else{new.push(new::phase(&raw,&v,path));oldb.push(old::phase(&raw,&v,path));olda.push(old::phase(&raw,&v,path));}}
 for a in [&mut olda,&mut oldb,&mut new]{a.sort_unstable();}
 println!("PAIR {n} {b} {k} {path} oldA {:.3} oldB {:.3} new {:.3} us",olda[count/2]as f64/1e3,oldb[count/2]as f64/1e3,new[count/2]as f64/1e3);
}
fn main(){let a=std::env::args().collect::<Vec<_>>();let n=a[2].parse().unwrap();let b=a[3].parse().unwrap();let m=a[5]=="1";if a[1]=="pair"{paired(n,b,&a[4],&a[5]);return}if a[1]=="old"{old::bench(n,b,&a[4],m)}else{new::bench(n,b,&a[4],m)}}
