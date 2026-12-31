#![allow(dead_code)]
mod wire;
#[cfg(not(new))]#[path="old/catalog.rs"]mod catalog;
#[cfg(new)]#[path="new/catalog.rs"]mod catalog;
#[cfg(not(new))]#[path="old/session_catalog.rs"]mod session_catalog;
#[cfg(new)]#[path="new/session_catalog.rs"]mod session_catalog;
use std::{collections::HashSet,sync::Arc,time::Instant,hint::black_box};
fn main(){
let args:Vec<_>=std::env::args().collect();let n:usize=args[1].parse().unwrap();let mode:usize=args[2].parse().unwrap();
let cards:Vec<_>=(0..n).map(|i|session_catalog::SessionEntry::<Arc<str>>{id:format!("chat-{i}").into(),title:format!("{} номер {i:06} общее",if i%3==0{"HELLO WORLD привет"}else{"some other title другой"}).into(),workspace:format!("workspace-{}",i%3).into(),project:uuid::Uuid::from_u128((i%3+1)as u128),running:false,pending:0}).collect();
let g=catalog::session_groups(&cards);let folds=HashSet::new();let mut drawer=session_catalog::SessionDrawer::default();let rounds=if mode==2{if n>4000{100}else{1000}}else{1_000_000};
let query=if mode==0{""}else{"привет"};let first=drawer.rows(&cards,&g,query,&folds);let now=Instant::now();let mut check=0usize;
for i in 0..rounds{let query=if mode==2 && i%2==0{"другой"}else{query};
 let next=black_box(drawer.rows(black_box(&cards),black_box(&g),black_box(query),black_box(&folds)));
 check=check.wrapping_add(next.len);if mode!=2{assert!(drawer.current(&first));}
}
println!("{n} {mode} {:.2} {check}",now.elapsed().as_nanos()as f64/rounds as f64)
}
