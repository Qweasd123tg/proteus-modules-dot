#![allow(dead_code)]
mod escape;
mod old;
mod new;
use std::{hint::black_box,time::Instant};
fn render(source:&str)->proteus_extension::Result<String>{
 Ok(markdown::to_html_with_options(source,&markdown::Options::gfm()).expect("gfm"))
}
fn main(){
 for bad in ["[guide](https://example.test?a=1&b=2)","[guide](javascript:abc)","[guide](//evil.test)"] {
   let source=format!("| Record | Guide |\n|---|---|\n{}",format!("| Record example | {bad} |\n").repeat(500));
   for pair in 0..11{
     let timings=|aa:bool|-> [f64;2] {
       let mut t=[0.;2];
       for j in 0..2{
         let old_branch=(pair+j)%2==0;
         let start=Instant::now();
         for _ in 0..15{
           let r=if old_branch || aa{old::Table::parse(black_box(&source)).unwrap().compile(render)} else{new::Table::parse(black_box(&source)).unwrap().compile(render)};
           black_box(r.unwrap().unwrap());
         }
         t[usize::from(!old_branch)]=start.elapsed().as_nanos()as f64/15.;
       }
       t
     };
     let (aa,ab)=if pair%2==0{(timings(true),timings(false))}else{let ab=timings(false);(timings(true),ab)};
     println!("{bad} {pair} {:.2} {:.2} {:.2} {:.2}",aa[0],aa[1],ab[0],ab[1]);
   }
 }
}
