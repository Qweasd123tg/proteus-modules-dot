#![allow(dead_code)]
mod escape;
mod old;
mod new;
use std::{hint::black_box,time::Instant};
fn main(){
 let fixtures=[
 ("4MiB-literal", "x".repeat(4*1024*1024)),
 ("4MiB-tail", format!("{}&<>\"","x".repeat(4*1024*1024-4))),
 ("4MiB-unicode", "Ж🧪字 ".repeat(4*1024*1024/10)),
 ("256KiB-literal", "x".repeat(256*1024)),
 ("256KiB-dense", "&<>\"".repeat(64*1024)),
 ("256KiB-links", format!("https://example.com/a?one=1&two=2 {} https://example.org/z", "x ".repeat(128*1024))),
 ("short","hello https://example.com/?a=1&b=2 <tag> 🧪".into()),
 ];
 for (name,source) in fixtures {
  assert_eq!(old::render("plain",&source).unwrap().to_string(),new::render("plain",&source).unwrap().to_string(),"{name}");
  let loops=(16*1024*1024/source.len()).min(3000).max(4);
  for pair in 0..9 {
    let mut t=[0.;2];
    for j in 0..2 {
      let old_branch=(pair+j)%2==0;
      let start=Instant::now();
      for _ in 0..loops {
         let value=if old_branch {old::render("plain",black_box(&source))} else {new::render("plain",black_box(&source))};
         black_box(value.unwrap());
      }
      t[usize::from(!old_branch)]=start.elapsed().as_nanos()as f64/loops as f64;
    }
    println!("{name} {pair} {:.2} {:.2}",t[0],t[1]);
  }
 }
}
