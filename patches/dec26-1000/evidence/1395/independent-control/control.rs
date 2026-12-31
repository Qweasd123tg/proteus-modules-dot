use serde::Deserialize;
use std::{sync::Arc, hint::black_box};
use gpui_shared_string::SharedString;
include!("../w-node-text/types.rs");
include!("../w-node-text/exact-adaptive.rs");
include!("../w-node-text/exact-native.rs");
#[derive(Clone,Copy,Debug,Default,Deserialize,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
enum Direction{#[default]Column,Row}
#[derive(Clone,Copy,Debug,Default,Deserialize,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
enum Gap{None,#[default]Small,Medium,Large}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
#[derive(Clone,Copy,Default)]
struct Time{parse:u64,mount:u64,total:u64,cleanup:u64}
macro_rules! phase {
 ($wire:expr,$mount:expr,$convert:expr,$ty:ty) => {{
   let t=cpu();
   let root:$ty=serde_json::from_str(black_box($wire)).unwrap();
   let p=cpu();
   let Incoming::View{root:Node::Stack{children,..},..}=&root else { panic!("fixture") };
   let painted=if $mount {
      Some(children.iter().map(|node| { let Node::Text{text,..}=node else { panic!("fixture") };($convert)(text)}).collect::<Vec<_>>())
   } else { None };
   black_box((&root,&painted));
   let m=cpu();
   drop(painted);drop(root);
   let d=cpu();
   Time{parse:p-t,mount:m-p,total:m-t,cleanup:d-t}
 }}
}
mod old{
use super::*;include!("../w-node-text/old.rs");
#[inline(never)]
pub fn run(raw:&str,mount:bool)->Time {phase!(raw,mount,|x:&String|SharedString::from(x.as_str()),Incoming)}
pub fn values(raw:&str)->Vec<String>{let Incoming::View{root:Node::Stack{children,..},..}=serde_json::from_str(raw).unwrap() else {panic!()};children.into_iter().map(|n| {let Node::Text{text,..}=n else{panic!()};text}).collect()}
}
mod new{
use super::*;include!("../w-node-text/new.rs");
#[inline(never)]
pub fn run(raw:&str,mount:bool)->Time {phase!(raw,mount,native_text,Incoming)}
pub fn values(raw:&str)->(Vec<String>,usize){let Incoming::View{root:Node::Stack{children,..},..}=serde_json::from_str(raw).unwrap() else {panic!()};let mut count=0;let out=children.into_iter().map(|n| {let Node::Text{text,..}=n else{panic!()};let painted=native_text(&text);assert_eq!(painted.as_str(),text.as_str());if let TextSource::Shared(s)=&text {count+=1;assert_eq!(painted.as_ptr(),s.as_ptr());}text.as_str().to_owned()}).collect();(out,count)}
}
fn median(times:&[Time],f:impl Fn(&Time)->u64)->f64 {let mut v:Vec<_>=times.iter().map(f).collect();v.sort_unstable();if v.len()%2==0 {(v[v.len()/2-1] as f64+v[v.len()/2] as f64)/2000.} else {v[v.len()/2] as f64/1000.}}
fn main(){
let a:Vec<_>=std::env::args().collect();let raw=std::fs::read_to_string(&a[1]).unwrap();let mount=a[2]=="mount";let groups:usize=a[3].parse().unwrap();
let oldv=old::values(&raw);let (newv,count)=new::values(&raw);assert_eq!(newv,oldv);
let bytes=oldv.iter().map(String::len).sum::<usize>();let rows=oldv.len();drop(oldv);drop(newv);
eprintln!("parity {} rows={} bytes={} shared={} mode={}",a[1],rows,bytes,count,a[2]);
let reps=if raw.len()>1_000_000 {12} else {48};let modes=[[0,1,2],[2,1,0],[1,2,0],[0,2,1],[2,0,1],[1,0,2]];
for g in 0..groups {
 for _ in 0..3 {old::run(&raw,mount);new::run(&raw,mount);}
 let mut samples:[Vec<Time>;3]=Default::default();
 for j in 0..reps {for m in modes[(g+j)%6] {samples[m].push(if m==2 {new::run(&raw,mount)} else {old::run(&raw,mount)});}}
 for (mode,s) in ["A","A2","B"].iter().zip(&samples){println!("{},{},{},{},{:.3},{:.3},{:.3},{:.3}",a[1],a[2],g,mode,median(s,|t|t.parse),median(s,|t|t.mount),median(s,|t|t.total),median(s,|t|t.cleanup));}
}
}
