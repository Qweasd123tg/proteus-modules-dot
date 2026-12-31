use serde::Deserialize;
use std::{sync::Arc, hint::black_box,fmt};
use gpui_shared_string::SharedString;
include!("types.rs");
fn shared<'de,D:serde::Deserializer<'de>>(d:D)->Result<Arc<str>,D::Error>{
 struct V;impl<'de>serde::de::Visitor<'de> for V{type Value=Arc<str>;
 fn expecting(&self,f:&mut fmt::Formatter<'_>)->fmt::Result{f.write_str("a string")}
 fn visit_str<E:serde::de::Error>(self,s:&str)->Result<Self::Value,E>{Ok(Arc::from(s))}
 fn visit_bytes<E:serde::de::Error>(self,s:&[u8])->Result<Self::Value,E>{let text=std::str::from_utf8(s).map_err(|_|E::invalid_value(serde::de::Unexpected::Bytes(s),&self))?;Ok(Arc::from(text))}
 }d.deserialize_str(V)
}
fn pss()->u64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
fn hwm()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find(|x|x.starts_with("VmHWM:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
macro_rules! run{($mode:ident,$n:expr,$b:expr,$kind:expr,$mount:expr,$convert:expr)=>{
 let wire=std::fs::read(format!("w-node-text/{}-{}-{}.json",$n,$b,$kind)).unwrap();
 let before=pss();let t=cpu();let nodes:Vec<Node>=serde_json::from_slice(&wire).unwrap();let parse=(cpu()-t)as f64/1000.;let parsed=pss();let unmounted_peak=hwm();
 let bytes=nodes.iter().map(|node|{let Node::Text{text,..}=node;text.len()}).sum::<usize>();
 let(mut mounted,mut peak,mut paint,mut frame)=(0,0,0.,0.);
 if $mount{
  let t=cpu();let painted=nodes.iter().map(|node|{let Node::Text{text,..}=node;($convert)(text)}).collect::<Vec<_>>();paint=(cpu()-t)as f64/1000.;mounted=pss();peak=hwm();
  let t=cpu();for _ in 0..30{let next=nodes.iter().map(|node|{let Node::Text{text,..}=node;($convert)(text)}).collect::<Vec<_>>();black_box(next);}frame=(cpu()-t)as f64/1000./30.;
  for(node,p)in nodes.iter().zip(&painted){let Node::Text{text,..}=node;assert_eq!(p.as_str(),&**text);}black_box(&painted);
 }
 println!("{} n{} {} {} bytes{} base{} parsed{} unmounted_peak{} mounted{} peak{} parse_us{:.3} mount_us{:.3} frame_us{:.3}",stringify!($mode),$n,$b,$kind,bytes,before,parsed,unmounted_peak,mounted,peak,parse,paint,frame);
 black_box((&wire,&nodes));
}}
mod old{use super::*;include!("old.rs");pub fn bench(n:usize,b:usize,k:&str,m:bool){run!(old,n,b,k,m,|s:&String|SharedString::from(s.as_str()));}}
mod new{use super::*;include!("new.rs");pub fn bench(n:usize,b:usize,k:&str,m:bool){run!(new,n,b,k,m,|s:&Arc<str>|SharedString::from(s.clone()));}}
fn main(){let a=std::env::args().collect::<Vec<_>>();let n=a[2].parse().unwrap();let b=a[3].parse().unwrap();let m=a[5]=="1";if a[1]=="old"{old::bench(n,b,&a[4],m)}else{new::bench(n,b,&a[4],m)}}
