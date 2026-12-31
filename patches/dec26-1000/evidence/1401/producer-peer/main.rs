mod header;
mod page;
use proteus_extension::{Value,ValueExt,json};
use std::sync::Arc;
fn run(k:&str,replies:Vec<Arc<Value>>){
 let entries:Vec<Value>=replies.iter().map(|r|json!({"path":r.str("path"),"status":"modified","revision":"r1"})).collect();
 let mut p=page::Page::default();let mut old=String::new();let mut raw=0;let mut wire=0;let mut shared=0;let mut last=0;
 for r in replies {
  if !p.push(&entries[p.count()],r){break}
  let (a,b)=p.pair(&entries,p.count()==entries.len());
  if let Some(b)=b{assert_eq!(a,b);shared+=1;}
  let v:Value=serde_json::from_slice(&a).unwrap();let patch=v.str("patch");
  assert!(patch.starts_with(&old));
  let f=v.list("files");assert!(f.len()>=p.count());assert!(f.len()<=40);
  for (i,x) in f.iter().enumerate().skip(p.count()){assert_eq!(x.str("message"),"Загрузка…");assert_eq!(x.str("path"),entries[i].str("path"));}
  old=patch.to_owned();last=a.len();raw+=old.len();wire+=a.len();
 }
 let (final_a,final_b)=p.pair(&entries,true);if let Some(b)=final_b{assert_eq!(final_a,b)}let final_v:Value=serde_json::from_slice(&final_a).unwrap();assert_eq!(final_v.str("patch"),old);assert_eq!(final_v.list("files").len(),p.count());println!("{k}: count={} full_raw={} cumulative_raw={raw} cumulative_widget_bytes={wire} last_pending_or_ready_widget_bytes={last} final_ready_widget_bytes={} shared_exact={shared}",p.count(),old.len(),final_a.len());
}
fn main(){
 let actual=std::fs::read_to_string("../http-charge-receipt-readonly/fixture/actual.patch").unwrap();
 let real=(0..40).map(|i|Arc::new(json!({"path":format!("a{i}"),"kind":"text","patch":actual,"revision":"r1"}))).collect();
 run("actual patch repeated",real);
 let moderate=(0..40).map(|i|Arc::new(json!({"path":format!("a{i}"),"kind":"text","patch":format!("diff --git a/a{i} b/a{i}\n--- a/a{i}\n+++ b/a{i}\n@@ -1,600 +1,600 @@\n{}{}",("-a".to_owned()+&"x".repeat(42)+"\n").repeat(600),("+b".to_owned()+&"y".repeat(42)+"\n").repeat(600)),"revision":"r1"}))).collect();
 run("moderate 40 valid",moderate);
 let mixed=(0..40).map(|i|Arc::new(match i%5{0=>json!({"path":format!("a{i}"),"kind":"text","patch":"x".repeat(170000),"revision":"r1"}),1=>json!({"path":format!("a{i}"),"kind":"binary","revision":"r1"}),2=>json!({"path":format!("a{i}"),"kind":"too_large"}),3=>json!({"path":format!("a{i}"),"kind":"unavailable"}),_=>json!({"path":format!("a{i}"),"kind":"text","patch":"","revision":"r1"})})).collect();
 run("mixed missing/empty/noLF",mixed);
}
