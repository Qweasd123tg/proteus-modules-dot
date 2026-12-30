#![allow(dead_code)]
mod inline_list;
mod graph;
mod history_data;
use std::fmt::Write as _;
use std::time::{Instant,Duration};
use std::hint::black_box;
use proteus_extension::{Value,ValueExt,json};
use proteus_extension::ui::{lane_segment,lanes};
use crate::graph::{Row,Segment};
use crate::history_data::{Log,LogEntry,RefKind};
mod old {
 use super::*;
 include!("old_extract.rs");
 pub(super) fn run(lanes:&mut Value,e:&[LogEntry],r:&[Row],p:usize) -> bool { append_lanes(lanes,e,r,Some("n1"),p) }
}
mod new {
 use super::*;
 include!("new_extract.rs");
 pub(super) fn run(lanes:&mut Value,e:&[LogEntry],r:&[Row],p:usize) -> bool { append_lanes(lanes,e,r,Some("n1"),p) }
}
fn page(start:usize,end:usize,fork:usize, dense:bool) -> Log {
 let entries=(start..end).map(|i|{
   let parents=if i==fork {vec![format!("n{}",i+1),format!("n{}",i+3)]}
      else if dense && i>=fork {vec![format!("off{i}"),format!("n{}",i+1)]}
      else {vec![format!("n{}",i+1)]};
   json!({"hash":format!("n{i}"),"summary":format!("s{i}"),"parents":parents,"author":"A","short":format!("n{i}"),"time": if i%11==0 {Some(1700000000.0)}else{None},"email":if i%7==0 {"123+bot@users.noreply.github.com"}else{""}})
 }).collect::<Vec<_>>();
 Log::decode_page(&json!({"entries":entries,"has_more":true}),true)
}
fn main(){
 for (prefix,tail,fork,dense,reorder,loops) in [
 (8192,100,usize::MAX,false,false,16),(3200,100,usize::MAX,false,false,30),
 (100,100,usize::MAX,false,false,100),(512,100,0,true,false,8),
 (512,100,0,false,true,32)] {
 let mut log=page(0,prefix,fork,dense);
 let mut mounted=old::graph_widget(&mut log,Some("n0"),None);
 if reorder {
   for row in mounted["rows"].as_array_mut().unwrap(){
     let fields=row.as_object_mut().unwrap();
     let lane=fields.shift_remove("lane").unwrap();
     fields.insert("lane".into(),lane);
   }
 }
 assert!(log.append_compatible_page::<true>(page(prefix,prefix+tail,fork,dense)));
 let layout=graph::layout(log.entries.iter().map(|e|(e.hash(),e.parents.ids())));
 let a=|mut widget:Value|{assert!(old::run(&mut widget,&log.entries,&layout,prefix));widget};
 let b=|mut widget:Value|{assert!(new::run(&mut widget,&log.entries,&layout,prefix));widget};
 assert_eq!(a(mounted.clone()).to_string(),b(mounted.clone()).to_string());
 for pair in 0..9{
   let mut durations=[Duration::ZERO;2];
   for i in 0..loops{
      let x=mounted.clone();let y=mounted.clone();
      if (pair+i)%2==0{
        let t=Instant::now();let u=a(x);durations[0]+=t.elapsed();drop(black_box(u));
        let t=Instant::now();let v=b(y);durations[1]+=t.elapsed();drop(black_box(v));
      }else{
        let t=Instant::now();let v=b(y);durations[1]+=t.elapsed();drop(black_box(v));
        let t=Instant::now();let u=a(x);durations[0]+=t.elapsed();drop(black_box(u));
      }
   }
   println!("{} {} {} {} {} {:.2} {:.2}",prefix, fork,dense,reorder,pair,durations[0].as_nanos()as f64/loops as f64,durations[1].as_nanos()as f64/loops as f64);
 }
 }
}
