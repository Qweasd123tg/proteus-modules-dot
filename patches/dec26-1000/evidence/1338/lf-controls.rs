#![allow(dead_code)]
mod escape;mod styled;mod checklist;mod wrapped_list;mod old;mod new;
use std::{hint::black_box,time::Instant};
fn fixture(n:usize,marker:&str,body:&str,loose:bool,ending:bool,crlf:bool)->String{
 let sep=match (crlf,loose){(true,true)=>"\r\n\r\n",(true,false)=>"\r\n",(false,true)=>"\n\n",_=>"\n"};
 let list=(0..n).map(|i|{
    if marker=="ordered" {format!("{}.) {body}",i+3).replace(".)",")")}else{format!("{marker} {body}")}
 }).collect::<Vec<_>>().join(sep);
 if ending {list+if crlf{"\r\n"}else{"\n"}}else{list}
}
fn paired(name:&str,s:&str,mut a:impl FnMut(),mut b:impl FnMut()){
 let loops=(4*1024*1024/s.len()).clamp(3,10000);
 for pair in 0..9 {
  let mut out=[0.;2];
  for j in 0..2{
   let first=(pair+j)%2==0;let start=Instant::now();
   for _ in 0..loops{if first{a()}else{b()}}
   out[!first as usize]=start.elapsed().as_nanos()as f64/loops as f64;
  }
  println!("{name} {} {pair} {:.2} {:.2}",s.len(),out[0],out[1]);
 }
}
fn main(){
 let body="Review the exact recorded comparison and preserve its notes.";
 let rich="Проверить результат & сохранить данные; compare A > B and retain output.";
 for(n,mark) in [(3000,"-"),(3000,"ordered"),(100,"-")]{
  let s=fixture(n,mark,body,false,true,false);
  assert_eq!(old::lf(&s),new::lf(&s));
  paired(&format!("lf-{mark}-{n}"),&s,||{black_box(old::lf(black_box(&s)));},||{black_box(new::lf(black_box(&s)));});
  assert_eq!(old::lf_compile(&s),new::lf_compile(&s));
  paired(&format!("lf-compile-{mark}-{n}"),&s,||{black_box(old::lf_compile(black_box(&s)));},||{black_box(new::lf_compile(black_box(&s)));});
 }
}
