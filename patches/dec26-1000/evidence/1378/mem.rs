use std::hint::black_box;
use proteus_contracts::app_protocol::config_builder::ConfigBuilderSnapshot;
use serde_json::json;
fn mem()->u64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()}
fn snapshot(n:usize,sz:usize)->ConfigBuilderSnapshot{
 let mut s=ConfigBuilderSnapshot::default();
 for slot in ["tool","context","model","hook"] { for i in 0..n {s.module_config.entry(slot.into()).or_default().insert(format!("module-{i}"),json!({"text":"x".repeat(sz),"limit":1}));} } s
}
macro_rules! run {($m:ident,$func:ident)=>{
fn $func(s:&ConfigBuilderSnapshot) {
 use $m::{Draft,FieldPath};
 let base=Draft::from_snapshot(s);let baseline=mem();
 let mut draft=base.clone();black_box(&draft);let opened=mem();
 let submitted=draft.clone();black_box(&submitted);let saved=mem();
 draft.edit_value(&FieldPath::new("tool","module-0","limit"),Some(json!(2)),None,&base);let edited=mem();
 black_box((&base,&draft,&submitted)); println!("{baseline},{opened},{saved},{edited}");
}
}}
run!(old,old_f);run!(new,new_f);
fn main(){let args=std::env::args().collect::<Vec<_>>();let s=snapshot(args[2].parse().unwrap(),args[3].parse().unwrap());black_box(&s);if args[1]=="old" {old_f(&s)} else {new_f(&s)}}
