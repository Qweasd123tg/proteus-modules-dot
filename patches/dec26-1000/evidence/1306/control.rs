#![allow(dead_code)]
mod escape;mod styled;mod inlines;mod old;mod new;
use std::{hint::black_box,time::Instant};
#[inline(never)] fn old_probe(s:&str)->bool{old::Paragraph::new(s).is_some()}
#[inline(never)] fn new_probe(s:&str)->bool{new::Paragraph::new(s).is_some()}
fn main(){
 for (kind,w,eol) in [("literal",700,"\r\n"),("literal",3000,"\n"),("literal",700,"\n")] {
  let source=std::iter::repeat_n("A first ordinary plain line without any markup.",w).collect::<Vec<_>>().join(eol);
  assert!(!old_probe(&source)&&!new_probe(&source));
  for pair in 0..11{
    let fs:[fn(&str)->bool;4]=if pair%2==0{[old_probe,new_probe,old_probe,old_probe]}else{[new_probe,old_probe,old_probe,old_probe]};
    let mut t=[0.;4];
    for (i,f) in fs.into_iter().enumerate(){
      let f=black_box(f);let start=Instant::now();
      for _ in 0..150{black_box(f(black_box(&source)));}
      t[i]=start.elapsed().as_nanos()as f64/150.;
    }
    if pair%2!=0{t.swap(0,1)}
    println!("{kind} {w} {} {pair} {:.1} {:.1} {:.1} {:.1}",eol.len(),t[0],t[1],t[2],t[3]);
  }
 }
}
