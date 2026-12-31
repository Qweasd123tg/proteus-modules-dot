use std::{hint::black_box,time::Instant};
use proteus_contracts::app_protocol::config_builder::ConfigBuilderSnapshot;
use serde_json::json;
macro_rules! run{($m:ident,$func:ident)=>{
fn $func(s:&ConfigBuilderSnapshot,how:&str,repeat:usize)->u128{
 use $m::{Draft,FieldPath};
 let start=Instant::now();
 match how {
  "open"=>for _ in 0..repeat{let base=Draft::from_snapshot(black_box(s));let d=base.clone();black_box((&base,&d));black_box(d.is_dirty(&base));},
  "edit"=>{let base=Draft::from_snapshot(s);let mut d=base.clone();let p=FieldPath::new("tool","module-0","limit");for i in 0..repeat{d.edit_value(&p,Some(json!(i+2)),None,&base);black_box(d.is_dirty(&base));}black_box(d);},
  "clean"=>{let base=Draft::from_snapshot(s);let d=base.clone();for _ in 0..repeat{black_box(black_box(&d).is_dirty(black_box(&base)));}}
 _=>unreachable!()}
 start.elapsed().as_nanos()
}
}}
run!(old,old_f);run!(new,new_f);
fn main(){
 for n in [0,1,8] {let mut s=ConfigBuilderSnapshot::default();for slot in ["tool","model","context","hook"] {for i in 0..n{s.module_config.entry(slot.into()).or_default().insert(format!("module-{i}"),json!({"limit":1,"text":"x".repeat(32)}));}}
 for action in ["open","edit","clean"] {let repeat=5000;for p in 0..7 {let mut a=[0;3];for i in 0..3 {let index=(i+p)%3;a[index]=if index==2{new_f(&s,action,repeat)}else{old_f(&s,action,repeat)}}println!("{n},{action},{p},{},{},{},{}",repeat,a[0],a[1],a[2]);}}
 }
}
