#![allow(dead_code)]
mod old;mod new;
use std::{hint::black_box,time::Instant};
fn main(){
 let child=r#"<rect x="2" y="4" width="30" height="20" fill="gray"/>"#.repeat(4200);
 for (name,header) in [
 ("no-viewport","<svg class=\"container\">"),
 ("valid-viewbox","<svg width=\"100%\" height=\"30\" viewBox=\"0 0 20 10\">"),
 ("nondefault","<svg width=\"321\" height=\"121\">"),
 ("small","<svg width=\"100%\" height=\"100%\">"),
 ]{
  let s=format!("{header}{}</svg>",if name=="small"{&child[..child.find("/>").unwrap()+2]}else{&child});
  let loops=(8*1024*1024/s.len()).clamp(16,5000);
  assert_eq!(old::dimensions(&s),new::dimensions(&s));
  for pair in 0..11{
    let timings=|aa:bool|-> [f64;2] {
       let mut out=[0.;2];
       for j in 0..2{
        let first=(pair+j)%2==0;let start=Instant::now();
        for _ in 0..loops{
          let (w,h)=if first||aa{old::dimensions(black_box(&s))}else{new::dimensions(black_box(&s))};
          black_box(proteus_extension::ui::svg(&s,w,h));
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
