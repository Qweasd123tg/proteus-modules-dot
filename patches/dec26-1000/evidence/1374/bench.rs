#![allow(dead_code)]
#[cfg(not(candidate))]#[path="old/markup.rs"]mod p;
#[cfg(candidate)]#[path="new/markup.rs"]mod p;
use std::{hint::black_box,sync::Arc,time::Instant,hash::{Hash,Hasher}};
fn main(){
 let a:Vec<_>=std::env::args().collect();let mode=&a[1];let n:usize=a[2].parse().unwrap();let iter:usize=a[3].parse().unwrap();
 let prose="x".repeat(n/2);
 let rich=format!("{prose} **bold** {prose}");
 let rich2=format!("{prose} __else__ {prose}");
 let plain="x".repeat(rich.len());
 let early=format!("**bold** {prose} {prose}");
 let tail=format!("{prose} {prose} **bold**");
 let short="**bold** and *italic*";
 let (source, setup, streaming, fresh)=match mode.as_str(){
  "hit"=>(&rich[..], vec![&rich[..]], false,false),
  "multi"=>(&rich[..],vec![&rich[..],&rich2[..]],false,false),
  "plain"=>(&plain[..],vec![],false,false),
  "plain-filled"=>(&plain[..],vec![&rich[..],&rich2[..]],false,false),
  "early"=>(&early[..],vec![&early[..]],false,false),
  "tail"=>(&tail[..],vec![&tail[..]],false,false),
  "small"=> (short,vec![short],false,false),
  "stream"=>(&rich[..],vec![&rich[..]],true,false),
  "cold"=>(&rich[..],vec![],false,true),
 _=>panic!()};
 let mut cache=p::Cache::<Arc<str>>::default();
 for s in &setup{black_box(cache.answer(s,false));}
 let r=cache.answer(source,streaming);
 let shape=match &r{p::AnswerProjection::Plain(s)=>format!("P{s}"),p::AnswerProjection::SharedPlain(s)=>format!("S{s}"),p::AnswerProjection::Blocks(p::Projection::Retained(b))=>format!("R{b:?}"),p::AnswerProjection::Blocks(p::Projection::Transient(b))=>format!("T{b:?}")};
 let mut hash=std::collections::hash_map::DefaultHasher::new();shape.hash(&mut hash);let hash=hash.finish();drop(r);
 let now=Instant::now();
 for i in 0..iter{
  if fresh {cache=Default::default();}
  let s=if mode=="multi" && i%2==0 {&rich2[..]}else{source};
  let v=cache.answer(black_box(s),black_box(streaming));black_box(v);
 }
 println!("{mode} {n} {:.2} {hash}",now.elapsed().as_nanos()as f64/iter as f64);
}
