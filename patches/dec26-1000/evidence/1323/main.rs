#![allow(dead_code)]
mod escape; mod styled; mod checklist; mod wrapped_list;
use wrapped_list::{NestedDashList, RoutedList};
use std::{hint::black_box,time::Instant};
#[inline(never)]
fn before(s:&str, math:bool)->Option<String>{
 if !s.starts_with("- ") || !s.contains("\n    - ") {return None;}
 let routed=NestedDashList::new(s).is_some()||NestedDashList::new_tasks(s).is_some();
 if !black_box(routed) {return None;}
 let s=black_box(s);
 if math && s.as_bytes().contains(&b'$') {return None;}
 NestedDashList::new(s).and_then(|x|x.render()).or_else(||NestedDashList::new_tasks(s)?.render())
}
#[inline(never)]
fn after(s:&str,math:bool)->Option<String>{
 if !s.starts_with("- ") || !s.contains("\n    - ") {return None;}
 let r=NestedDashList::new(s).or_else(||NestedDashList::new_tasks(s)).map(RoutedList::Nested)?;
 black_box(r).render_exact(black_box(s),math)
}
fn main(){
 let literal="- Inspect the actual source and preserve exact output.\n  - Compare measured values and verify the result.\n    - Record the original baseline and preserve output.\n";
 let phrase="- Keep *the current catalog*, then compare **the earlier baseline**.\n  - Record `these.rs` and *the two values* with ~~old~~ records.\n    - Проверь *историю прошлого чата* и **текущую модель**.\n";
 let tasks="- [x] Inspect the actual source and preserve exact output.\n  - [ ] Compare measured values and verify the result.\n    - [X] Record the original baseline and preserve output.\n";
 let fixtures=[
 ("literal-3k",literal.repeat(1000),true,true),
 ("phrases-3k",phrase.repeat(1000),true,true),
 ("tasks-3k",tasks.repeat(1000),true,true),
 ("literal-30k",literal.repeat(10000),true,true),
 ("phrases-30k",phrase.repeat(10000),true,true),
 ("literal-3k-no-math",literal.repeat(1000),false,true),
 ("small-360",literal.repeat(120),true,true),
 ("below-threshold",literal.repeat(100),true,false),
 ("late-invalid",format!("{}    - Read [external](https://example.test).",literal.repeat(1000)),true,false),
 ("crlf",literal.repeat(1000).replace('\n',"\r\n"),true,false),
 ("flat", "- Ordinary record and exact captured text.\n".repeat(3000),true,false),
 ];
 for (name,source,math,admitted) in fixtures.into_iter().skip(std::env::args().nth(1).and_then(|x|x.parse().ok()).unwrap_or(0)) {
  let a=before(&source,math);let b=after(&source,math);
  assert_eq!(a,b,"{name}");assert_eq!(a.is_some(),admitted,"{name}");
  if let Some(html)=a{assert_eq!(html,markdown::to_html_with_options(&source,&markdown::Options::gfm()).unwrap(),"{name} GFM");}
  let loops=(2*1024*1024/source.len()).clamp(3,96);
  for pair in 0..9 {
   let mut t=[0.;2];
   for j in 0..2{
    let old_branch=(pair+j)%2==0;
    let start=Instant::now();
    for _ in 0..loops{
      let r=if old_branch {before(black_box(&source),math)} else{after(black_box(&source),math)};
      black_box(r);
    }
    t[usize::from(!old_branch)]=start.elapsed().as_nanos()as f64/loops as f64;
   }
   println!("{name} {} {pair} {:.2} {:.2}",source.len(),t[0],t[1]);
  }
 }
}
