#![allow(dead_code)]
mod escape;
mod styled;
mod inlines;
mod old;
mod new;
use std::{hint::black_box,time::Instant};
use proteus_extension::Result;
fn gfm(s:&str)->Result<String>{markdown::to_html_with_options(s,&markdown::Options::gfm()).map_err(|e|anyhow::anyhow!("{e}"))}
fn main(){
 for (kind,rows) in [
 ("literal-code",vec!["Run `cargo test --locked` before collecting the result.","Inspect ``rg --matches <notes>`` and keep all punctuation.","Compare `cargo   check --all-targets`) with ordinary output."]),
 ("mixed",vec!["Use `cargo test --locked` before [the review](/fixture).","Keep ``git status --short``, then verify *ordinary* output.","Run `cargo fmt --check` and keep the result."]),
 ("dense-code",vec!["Run `a b` `c d` `e f` ``g h``, `i j` `k l`, `m n` `o p`."]),
 ("literal-only",vec!["A first ordinary plain line without any markup."]),
 ]{
 for (width,eol) in [(700usize,"\n"),(3000,"\n"),(700,"\r\n")]{
 let source=(0..width).map(|i|rows[i%rows.len()]).collect::<Vec<_>>().join(eol);
 let expected=old::Paragraph::new(&source).map(|p|p.compile(gfm));
 let actual=new::Paragraph::new(&source).map(|p|p.compile(gfm));
 assert_eq!(expected.as_ref().map(|x|x.as_ref().unwrap()),actual.as_ref().map(|x|x.as_ref().unwrap()),"{kind} {eol:?}");
 if kind=="literal-code"||kind=="dense-code" {
  assert_eq!(actual.as_ref().unwrap().as_ref().unwrap().as_ref().unwrap(),&gfm(&source).unwrap());
 }
 let loops=if kind=="mixed"{4}else{(8*1024*1024/source.len()).min(120).max(5)};
 for pair in 0..9{
   let mut durations=[0.;2];
   for j in 0..2{
     let before=(pair+j)%2==0;let start=Instant::now();
     for _ in 0..loops{
       let source=black_box(&source);
       let r=if before{old::Paragraph::new(source).map(|p|p.compile(gfm).unwrap())}
       else{new::Paragraph::new(source).map(|p|p.compile(gfm).unwrap())};
       black_box(r);
     }
     durations[usize::from(!before)]=start.elapsed().as_nanos()as f64/loops as f64;
   }
   println!("{kind} {width} {} {pair} {:.2} {:.2}",eol.len(),durations[0],durations[1]);
 }
 }
 }
}
