#![allow(dead_code)]
#[cfg(candidate)]#[path="new-fixture/markup.rs"]mod p;
#[cfg(not(candidate))]#[path="old-fixture/markup.rs"]mod p;
use markdown::{to_mdast,ParseOptions};
use std::{hint::black_box,time::Instant};
fn source(mode:&str,n:usize)->String{match mode{
"bullet"=>"- **Processed** data and report.\n".repeat(n),
"task"=>"- [x] Check **response** and data.\n- [ ] Review.\n".repeat(n),
"ordered-rich"=>"1. **Processed** data and report.\n".repeat(n),
"ordered-literal"=>"1. Ordinary row and result.\n".repeat(n),
"nested"=>"- **Hello**\n  - [x] A *rich* child.\n  - more.\n".repeat(n),
"prose"=>"Text with **emphasis** and `code`.\n\n".repeat(n),
_=>panic!()}}
fn main(){let a:Vec<_>=std::env::args().collect();let mode=&a[1];let phase=&a[2];let n:usize=a[3].parse().unwrap();let iters:usize=a[4].parse().unwrap();let source=source(mode,n);let tree=to_mdast(&source,&ParseOptions::gfm()).unwrap();let first=match phase.as_str(){"collect"=>p::collect_tree(tree.clone()),"parse"=>p::parse_fixture(&source),"direct"=>p::direct_fixture(&source),_=>panic!()};let mut h=std::collections::hash_map::DefaultHasher::new();use std::hash::{Hash,Hasher};format!("{first:?}").hash(&mut h);let checksum=h.finish();let slots=first.len();let cap=p::capacity_fixture(&first);drop(first);let mut ns=0;let mut total=0;for _ in 0..iters{let prepared=(phase=="collect").then(||tree.clone());let t=Instant::now();let value=match phase.as_str(){"collect"=>p::collect_tree(black_box(prepared.unwrap())),"parse"=>p::parse_fixture(black_box(&source)),"direct"=>p::direct_fixture(black_box(&source)),_=>unreachable!()};ns+=t.elapsed().as_nanos();total+=black_box(value.len());drop(value);}assert_eq!(total,slots*iters);println!("{mode} {phase} {n} {:.2} {slots} {cap} {checksum}",ns as f64/iters as f64);}
