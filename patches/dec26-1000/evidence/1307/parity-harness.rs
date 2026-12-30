#![allow(dead_code)]
mod inline_list;
mod graph;
mod history_data;
use std::fmt::Write as _;
use std::time::Instant;
use std::hint::black_box;
use proteus_extension::{Value,ValueExt,json};
use proteus_extension::ui::{lane_segment, lanes,fill,note};
use crate::graph::{Row,Segment};
use crate::history_data::{Log,LogEntry,RefKind};
include!("history_extract.rs");

fn page(start:usize,end:usize,fork:usize, dense:bool) -> Log {
 let entries=(start..end).map(|i|{
   let parents=if i==fork {vec![format!("n{}",i+1),format!("n{}",i+3)]}
      else if dense && i>=fork {vec![format!("off{i}"),format!("n{}",i+1)]}
      else {vec![format!("n{}",i+1)]};
   json!({"hash":format!("n{i}"),"summary":format!("s{i}"),"parent":null,"parents":parents,"author":"A","short":format!("n{i}")})
 }).collect::<Vec<_>>();
 Log::decode_page(&json!({"entries":entries,"has_more":true}),true)
}
fn root(lanes:Value)-> Value {fill(vec![fill(vec![note("toolbar"),lanes])])}
fn reference(log:&Log,selected:Option<&str>)->Value {
 let layout=graph::layout(log.entries.iter().map(|e|(e.hash(),e.parents.ids())));
 graph_with_layout(&log.entries,&layout,selected)
}

fn parity() {
 for prefix in [1usize,2,100,128,129,257,1024,3200] {
   for tail in [1,2,9,100] {
     for (fork,dense) in [(usize::MAX,false),(prefix.saturating_sub(1),false),(prefix,false),(prefix+1,false),(0,false),(prefix,true)] {
       let mut log=page(0,prefix,fork,dense);
       let old=graph_widget(&mut log,Some("n0"),None);
       let prior=root(old);
       let p=page(prefix,prefix+tail,fork,dense);
       assert!(log.append_compatible_page::<true>(p));
       let expected=reference(&log,Some("n1"));
       let got=graph_widget_appending(&mut log,Some("n1"),Some(prior),prefix);
       assert_eq!(got.to_string(),expected.to_string(),"prefix {prefix} tail {tail} fork {fork} dense {dense}");
     }
   }
 }
 println!("parity: 192 graph+wire pairs match independent graph::layout");
}
fn bench(prefix:usize,tail:usize,fork:usize,dense:bool,loops:usize){
  let mut log=page(0,prefix,fork,dense);
  let old=root(graph_widget(&mut log,Some("n0"),None));
  assert!(log.append_compatible_page::<true>(page(prefix,prefix+tail,fork,dense)));
  let mut sum=std::time::Duration::ZERO;
  for _ in 0..loops{
    let old=old.clone();
    let t=Instant::now();
    let output=graph_widget_appending(&mut log,Some("n1"),Some(old),prefix);
    sum+=t.elapsed();drop(black_box(output));
  }
  println!("{prefix} {tail} {fork} {dense} {:.3}",sum.as_nanos() as f64/loops as f64);
}
fn main() {
 let args:Vec<String>=std::env::args().collect();
 if args.len()==1 {parity();return;}
 bench(args[1].parse().unwrap(),args[2].parse().unwrap(),args[3].parse().unwrap(),args[4].parse().unwrap(),args[5].parse().unwrap());
}
