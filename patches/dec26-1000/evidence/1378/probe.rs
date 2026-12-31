use std::hint::black_box;
use std::time::Instant;
use serde_json::{json, Value};
use proteus_contracts::app_protocol::config_builder::ConfigBuilderSnapshot;
use std::collections::BTreeMap;
fn snapshot(n:usize, sz:usize) -> ConfigBuilderSnapshot {
 let mut s=ConfigBuilderSnapshot::default();
 for slot in ["tool","context","model","hook"] {
  s.module_config.insert(slot.to_owned(), (0..n).map(|i| (format!("module-{i}"),json!({"text":format!("{i}:{}", "x".repeat(sz)), "limit":1,"array":[true, null, 2, "hello"]}))).collect::<BTreeMap<_,_>>());
 } s
}
macro_rules! workload {($mod:ident,$func:ident) => {
fn $func(s:&ConfigBuilderSnapshot, action:&str, repeats:usize)->(u128,u64){
 use $mod::{Draft,FieldPath};
 let base=Draft::from_snapshot(s);
 let p=FieldPath::new("tool","module-0","limit");
 let start=Instant::now(); let mut sum=0u64;
 for i in 0..repeats {
   let mut d=black_box(&base).clone();
   match action {
    "open" => {sum+=d.is_dirty(&base) as u64; black_box(&d);}
    "focus" => { for _ in 0..10 {sum+=black_box(d.is_dirty(&base)) as u64;} black_box(&d);}
    "unrelated" => {d.set_module("context","custom"); for _ in 0..10 {sum+=black_box(d.is_dirty(&base)) as u64;} let saved=d.clone(); black_box(&saved); sum+= saved.changes(&base).modules.len() as u64; }
    "edit" => {d.edit_value(&p,Some(json!(i+2)),None,&base); for _ in 0..10 {sum+=black_box(d.is_dirty(&base)) as u64;} let sent=d.clone(); sum+=sent.changes(&base).module_config.len() as u64; d.reset_value(&p,&base); sum+=d.is_dirty(&base) as u64; black_box(sent);}
    "ack" => {d.set_module("context","custom"); let submitted=d.clone(); let mut accepted=base.clone(); accepted.edit_value(&p, Some(json!(i+2)),None,&base); d.set_tool("x",true); let c=d.rebase_acknowledged(&submitted,&accepted, std::iter::empty()); sum+=c.len() as u64; sum+=d.changes(&accepted).module_config.len() as u64;black_box(d);}
    _=>unreachable!()
   }
 }
 (start.elapsed().as_nanos(),sum)
}
}}
workload!(old,old_fn); workload!(new,new_fn);
fn main() {
 let n:usize=std::env::args().nth(1).unwrap().parse().unwrap();
 let size:usize=std::env::args().nth(2).unwrap().parse().unwrap();
 let s=snapshot(n,size);
 let reps=(4_000_000/(n.max(1)*size.max(16))).clamp(20,10000);
 for action in ["open","focus","unrelated","edit","ack"] {
  for pair in 0..7 {
   let mut out=[(0,0);3];
   for k in 0..3 { let index=(k+pair)%3; out[index]= if index==2 {new_fn(&s,action,reps)} else {old_fn(&s,action,reps)}; }
   assert_eq!(out[0].1,out[1].1); assert_eq!(out[0].1,out[2].1);
   println!("{n},{size},{action},{pair},{},{},{},{}",reps,out[0].0,out[1].0,out[2].0);
  }
 }
}
