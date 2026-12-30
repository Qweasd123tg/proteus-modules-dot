mod stock{include!("stock.rs");}
mod series{include!("series.rs");}
use std::{hint::black_box,time::Instant};
fn source(k:&str)->String {
 match k {
 "large-open"=>format!("```rust\n{}", "let response = \"Some measured result.\";\n".repeat(20000)),
 "intro-table"=>format!("Here are the measured results:\n\n| Module | Value | Status |\n| :--- | ---: | :---: |\n{}", "| Measured node | 32.5 | Проверено |\n".repeat(1500)),
 "ordered"=>format!("Steps to reproduce:\n\n{}", "17. [x] Review the current measured result.\n\n1. Preserve the trace.\n\n".repeat(800).trim_end()),
 "crlf"=>"Review the current result and preserve the requested outcome.\r\n".repeat(1000),
 "ordinary"=>"Review the current result and preserve the requested outcome.\n".repeat(1000),
 "tiny"=>"A typical short answer with a normal line.\n".repeat(3),
 _=>unreachable!()
 }
}
fn main(){
 let args:Vec<String>=std::env::args().collect();
 if args.len()==3 {
   let s=source(&args[2]);
   if args[1]=="stock"{let x=stock::run(&s);black_box(&x);std::thread::sleep(std::time::Duration::from_millis(15));println!("{}",x.len());}
   else{let x=series::run(&s);black_box(&x);std::thread::sleep(std::time::Duration::from_millis(15));println!("{}",x.len());}
   return
 }
 for k in ["large-open","intro-table","ordered","crlf","ordinary","tiny"] {
  let s=source(k); let a=stock::run(&s); let b=series::run(&s); assert_eq!(format!("{a:?}"),format!("{b:?}"),"{k}");
  drop(a);drop(b);
  let reps=if k=="tiny"{200}else if k=="ordinary"{50}else{1};
  let runa=||{let t=Instant::now();for _ in 0..reps{black_box(stock::run(black_box(&s)));}t.elapsed().as_nanos() as f64/reps as f64};
  let runb=||{let t=Instant::now();for _ in 0..reps{black_box(series::run(black_box(&s)));}t.elapsed().as_nanos() as f64/reps as f64};
  let(mut aa,mut ab,mut a,mut b)=(vec![],vec![],vec![],vec![]);
  for i in 0..5{let x=runa();let(y,z)=if i%2==0{(runa(),runb())}else{let z=runb();(runa(),z)};aa.push(y/x);ab.push(z/x);a.push(x);b.push(z);}
  let wins=ab.iter().filter(|&&v|v<1.).count();for v in [&mut aa,&mut ab,&mut a,&mut b]{v.sort_by(|a,b|a.total_cmp(b));}
  println!("{k} {} {}->{}ns AA{:+.2}% AB{:+.2}% {wins}/5",s.len(),a[2] as u64,b[2] as u64,(aa[2]-1.)*100.,(ab[2]-1.)*100.);
 }
}
