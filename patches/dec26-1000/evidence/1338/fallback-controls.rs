#![allow(dead_code)]
mod escape;mod styled;mod checklist;mod wrapped_list;mod old;mod new;
use std::{hint::black_box,time::Instant};
fn main(){
 let body="- Review the exact recorded comparison and preserve its notes.\r\n";
 let cases=[
 ("mixed-tail-3k",body.repeat(3000)+"- LF text\n"),
 ("mixed-middle-3k",body.repeat(1500)+"- LF text\n"+&body.repeat(1500)),
 ("late-rich-3k",body.repeat(3000)+"- Read [external](/x)\r\n"),
 ("mixed-tail-30k",body.repeat(30000)+"- LF text\n"),
 ];
 for (name,s) in cases{
  assert!(old::phase(&s).is_none()&&new::phase(&s).is_none());
  let loops=(4*1024*1024/s.len()).clamp(6,100);
  for pair in 0..11{
   let timings=|aa:bool|-> [f64;2] {
    let mut out=[0.;2];
    for j in 0..2{
     let first=(pair+j)%2==0;let start=Instant::now();
     for _ in 0..loops{
      black_box(if first||aa{old::phase(black_box(&s))}else{new::phase(black_box(&s))});
     }
     out[!first as usize]=start.elapsed().as_nanos()as f64/loops as f64;
    }
    out
   };
   let (aa,ab)=if pair%2==0{(timings(true),timings(false))}else{let ab=timings(false);(timings(true),ab)};
   println!("{name} {pair} {:.2} {:.2} {:.2} {:.2}",aa[0],aa[1],ab[0],ab[1]);
  }
 }
}
