#![allow(dead_code)]
mod escape; mod styled; mod checklist; mod wrapped_list;
use wrapped_list::{HeadedDashLists, RoutedList};
use std::{hint::black_box,time::Instant};
#[inline(never)]
fn before(s:&str,math:bool)->Option<String>{
 if !black_box(HeadedDashLists::proves(s)) {return None;}
 let s=black_box(s);
 if math && s.as_bytes().contains(&b'$') {return None;}
 HeadedDashLists::new(s)?.render()
}
#[inline(never)]
fn after(s:&str,math:bool)->Option<String>{
 let proof=RoutedList::Headed(s,HeadedDashLists::new(s)?);
 black_box(proof).render_exact(black_box(s),math)
}
fn document(body:&str, sections:usize, rows:usize)->String{
 (0..sections).map(|i|format!("{} Exact heading & notes\n\n{}","#".repeat(i%6+1),body.repeat(rows).trim_end_matches('\n')))
   .collect::<Vec<_>>().join("\n\n")+"\n"
}
fn main(){
 let literal="- Inspect the actual source and preserve exact output.\n  - Compare measured values and verify the result.\n    - Record the original baseline and preserve output.\n";
 let phrase="- Keep *the current catalog*, then compare **the earlier baseline**.\n  - Record `these.rs` and *the two values* with ~~old~~ records.\n    - Проверь *историю прошлого чата* и **текущую модель**.\n";
 let fixtures=[
 ("one-3k",document(literal,1,1000),true,true),
 ("eight-3k",document(literal,8,125),true,true),
 ("16-phrases-3k",document(phrase,16,64),true,true),
 ("32-30k",document(literal,32,313),true,true),
 ("small-360",document(literal,1,120),true,true),
 ("one-3k-no-math",document(literal,1,1000),false,true),
 ("below-threshold",document(literal,1,50),true,false),
 ("late-invalid-32",format!("{}    - Read [external](https://example.test).",document(literal,32,32)),true,false),
 ("over32",document(literal,33,22),true,false),
 ("crlf",document(literal,4,80).replace('\n',"\r\n"),true,false),
 ("ordinary-headed","# Ordinary heading\n\n".to_owned()+&"An ordinary description of previous results.\n".repeat(600),true,false),
 ("flat",literal.repeat(1000),true,false),
 ];
 for(name,source,math,admitted) in fixtures {
   let a=before(&source,math);let b=after(&source,math);assert_eq!(a,b,"{name}");assert_eq!(a.is_some(),admitted,"{name}");
   if let Some(html)=a{assert_eq!(html,markdown::to_html_with_options(&source,&markdown::Options::gfm()).unwrap(),"{name} GFM");}
   let loops=(2*1024*1024/source.len()).clamp(3,96);
   for pair in 0..9{
    let mut t=[0.;2];
    for j in 0..2{
     let old_branch=(pair+j)%2==0;
     let start=Instant::now();
     for _ in 0..loops{
      black_box(if old_branch{before(black_box(&source),math)} else{after(black_box(&source),math)});
     }
     t[usize::from(!old_branch)]=start.elapsed().as_nanos()as f64/loops as f64;
    }
    println!("{name} {} {pair} {:.2} {:.2}",source.len(),t[0],t[1]);
   }
 }
}
