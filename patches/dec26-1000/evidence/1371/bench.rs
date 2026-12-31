#![allow(dead_code)]
mod wire;
#[cfg(not(new))]#[path="old/catalog.rs"]mod catalog;
#[cfg(new)]#[path="new/catalog.rs"]mod catalog;
#[cfg(not(new))]#[path="old/session_catalog.rs"]mod session_catalog;
#[cfg(new)]#[path="new/session_catalog.rs"]mod session_catalog;
use std::{collections::HashSet, sync::Arc, time::Instant, hint::black_box};
fn main(){
let args:Vec<_>=std::env::args().collect();let n:usize=args[1].parse().unwrap();let mode:usize=args[2].parse().unwrap();let groups_n:usize=args[3].parse().unwrap();
let cards:Vec<_>=(0..n).map(|i|session_catalog::SessionEntry::<Arc<str>>{id:format!("chat-{i}").into(),title:format!("{} номер {i:06} общее",if i%3==0{"HELLO WORLD привет"}else{"some other title другой"}).into(),workspace:format!("workspace-{j}",j=i%groups_n).into(),project:uuid::Uuid::from_u128((i%groups_n+1)as u128),running:i==n-1,pending:0}).collect();
let g=catalog::session_groups(&cards);let mut folds=HashSet::new();let query=match mode{0=>"",1=>"привет",2=>"общее",3=>"00000",_=>unreachable!()};
let mut drawer=session_catalog::SessionDrawer::default();let mut layout=drawer.rows(&cards,&g,query,&folds);let rounds=if n<=100{1000}else if n<=4096{200}else{50};let project=cards[0].project;
let mut elapsed=0;let mut check=0usize;
for _ in 0..rounds {
 let now=Instant::now();
 drawer.toggle(project,&mut folds);assert!(!drawer.current(&layout));let new=drawer.rows(&cards,&g,query,&folds);black_box(&new);elapsed+=now.elapsed().as_nanos();
 let mut seq=0usize;for row in 0..new.len {match new.line(row,&g).unwrap(){session_catalog::SessionLine::Project{first,count,open}=>seq=seq.wrapping_add(first.wrapping_mul(37)+count.wrapping_mul(13)+open as usize),session_catalog::SessionLine::Chat(i)=>seq=seq.wrapping_add(i.wrapping_mul(31))}}
 check=check.wrapping_mul(31).wrapping_add(seq);layout=new;
}
println!("{n} {mode} {groups_n} {:.1} {check}",elapsed as f64/rounds as f64)
}
