#![allow(dead_code)]
#[path="old/markup.rs"]mod old;
#[path="new/markup.rs"]mod new;
use std::{hint::black_box,sync::Arc};
fn main(){
 let a=std::env::args().collect::<Vec<_>>();let n=a[2].parse::<usize>().unwrap();
 let unit=if a[3]=="wrap"{"The result is exactly the current output.\n"}else{"The result is exactly the current output. "};
 let mut s=unit.repeat(n.div_ceil(unit.len()));s.truncate(n);s.truncate(s.trim_end().len());s.push_str(" **end**");
 let hash=if a[1]=="old"{
 let mut c=old::Cache::<Arc<str>>::default();match black_box(c.answer(black_box(&s),true)){old::AnswerProjection::Blocks(old::Projection::Transient(b))=>{black_box(&b);b.len()},_=>panic!()}
 }else{
 let mut c=new::Cache::<Arc<str>>::default();match black_box(c.answer(black_box(&s),true)){new::AnswerProjection::Blocks(new::Projection::Transient(b))=>{black_box(&b);b.len()},_=>panic!()}
 };
 println!("{hash}");
}
