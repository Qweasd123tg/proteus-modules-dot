use std::{alloc::{GlobalAlloc, Layout,System}, sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed}};
mod core {pub use proteus_contracts::app_protocol::topology::{TopologySnapshot,TopologyEdge,SlotTopology};}
use core::{TopologySnapshot,TopologyEdge,SlotTopology};
mod helpers;
mod baseline;
mod candidate;

struct A;
#[global_allocator] static ALLOC:A=A;
static COUNT:AtomicBool=AtomicBool::new(false);
static N:AtomicUsize=AtomicUsize::new(0);
static B:AtomicUsize=AtomicUsize::new(0);
unsafe impl GlobalAlloc for A{
 unsafe fn alloc(&self,l:Layout)->*mut u8 {if COUNT.load(Relaxed){N.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);} unsafe{System.alloc(l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{if COUNT.load(Relaxed){N.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);} unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn run(f:impl FnOnce()->String)->(usize,usize,String){
 N.store(0,Relaxed);B.store(0,Relaxed);COUNT.store(true,Relaxed);let out=f();COUNT.store(false,Relaxed);
 (N.load(Relaxed),B.load(Relaxed),out)
}
fn main(){
 let labels = ["", "|", "uses", "\"", "\\", "\\\"", "\n", r#"\n"#,
     " X | n2\n    n1 -->", " n11", "a\r\n\t", " 🦀 ", "foo| style n1 fill:red"];
 let keys = ["config", "slot:workflow", "slot:model", "slot:absent", "tools"];
 let mut corner = TopologySnapshot{
     slots:vec![SlotTopology{id:"workflow".into(),category:"pipeline".into(),..Default::default()},
                SlotTopology{id:"model".into(),category:"pipeline".into(),..Default::default()}],
     tools:vec![proteus_contracts::app_protocol::topology::ToolTopology{
         name:"inert".into(),registered:true,..Default::default()}],
     ..Default::default()
 };
 for from in keys {
     for to in keys {
         for label in labels.into_iter().map(Some).chain([None]) {
             for kind in ["runtime", "uses", "other"] {
                 for _ in 0..2 {
                     corner.edges.push(TopologyEdge{from:from.into(),to:to.into(),kind:kind.into(),label:label.map(str::to_owned)});
                 }
             }
         }
     }
 }
 assert_eq!(baseline::render_topology_mermaid(&corner),candidate::render_topology_mermaid(&corner));
 println!("{} edge fixtures incl. mixed escaped labels, omitted endpoints and registry alias: exact output",corner.edges.len());
 for (n,unique,escape) in [(20,16,false),(100,100,false),(1000,32,true),(1000,1000,true)]{
  let snapshot=TopologySnapshot{
   slots: vec![SlotTopology{id:"workflow".into(),category:"pipeline".into(),..Default::default()}, SlotTopology{id:"model".into(),category:"pipeline".into(),..Default::default()}],
   edges:(0..n).map(|i| {
    let k=i%unique;
    TopologyEdge{from:"slot:workflow".into(),to:"slot:model".into(),kind:"runtime".into(),label:Some(if escape{format!(r#"Ж {k} "тест" \ → | .."#)}else{format!("phase {k}")})}
   }).collect(),
   ..Default::default()
  };
  let a=run(||baseline::render_topology_mermaid(&snapshot));
  let b=run(||candidate::render_topology_mermaid(&snapshot));
  assert_eq!(a.2,b.2);
  println!("{n}/{unique} input/unique edges; {} identical output bytes; {} -> {} calls; {} -> {} requested bytes",a.2.len(),a.0,b.0,a.1,b.1);
 }
}
