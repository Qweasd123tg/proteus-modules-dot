use gpui::{WindowTextSystem, NoopTextSystem, TextSystem, TextRun, ShapedLine, SharedString, font, px, Pixels};
use std::{sync::Arc,hint::black_box,time::Instant};
include!("helper.rs");
#[inline(never)]
fn old_request(system:&WindowTextSystem,text:&SharedString,run:&TextRun,size:Pixels){black_box(system.shape_line(text.clone(),size,std::slice::from_ref(run),None).width().ceil());}
#[inline(never)]
fn old_prepaint(system:&WindowTextSystem,text:&SharedString,run:&TextRun,size:Pixels)->ShapedLine{
 system.shape_line(text.clone(),size,std::slice::from_ref(run),None)
}
#[inline(never)]
fn new_request(system:&WindowTextSystem,text:&SharedString,generation_source:&TextSystem,run:&TextRun,size:Pixels)->Option<Box<PreparedLine>>{
 if text.len()<RETAIN_SHAPED_LABEL_BYTES{
   black_box(system.shape_line(text.clone(),size,std::slice::from_ref(run),None).width().ceil());
   return None
 }
 let generation=generation_source.font_database_generation();
 let line=system.shape_line(text.clone(),size,std::slice::from_ref(run),None);
 black_box(line.width().ceil());
 Some(Box::new(PreparedLine{run:run.clone(),font_size:size,generation,line}))
}
#[inline(never)]
fn new_prepaint(system:&WindowTextSystem,text:&SharedString,generation_source:&TextSystem,run:&TextRun,size:Pixels,prepared:&mut Option<Box<PreparedLine>>)->ShapedLine{
 let saved=if prepared.is_some(){PreparedLine::take_current(prepared,run,size,||generation_source.font_database_generation())}else{None};
 saved.unwrap_or_else(||system.shape_line(text.clone(),size,std::slice::from_ref(run),None))
}
#[inline(never)]
fn old(system:&WindowTextSystem,text:&SharedString,generation_source:&TextSystem,run:&TextRun,size:Pixels)->ShapedLine{
 old_request(system,text,run,size);black_box(generation_source);old_prepaint(system,text,run,size)
}
#[inline(never)]
fn new(system:&WindowTextSystem,text:&SharedString,generation_source:&TextSystem,run:&TextRun,size:Pixels)->ShapedLine{
 let mut state=new_request(system,text,generation_source,run,size);
 new_prepaint(system,text,generation_source,run,size,&mut state)
}
fn main() {
 let generation_source=Arc::new(TextSystem::new(Arc::new(NoopTextSystem::new())));
 let system=WindowTextSystem::new(generation_source.clone());
 let n:usize=std::env::args().nth(1).unwrap().parse().unwrap();
 let text:SharedString="a".repeat(n).into();let run=TextRun{len:n,font:font("fixture"),..Default::default()}; let size=px(14.);
 let reference=old(&system,&text,&generation_source,&run,size);let actual=new(&system,&text,&generation_source,&run,size);
 assert_eq!(reference.width(),actual.width());assert_eq!(reference.len(),actual.len());
 let stat=||std::fs::read_to_string("/proc/self/schedstat").unwrap().split_whitespace().next().unwrap().parse::<u64>().unwrap();
 let iters=(150_000_000/n).clamp(64,200000);
 for (label,f) in [("old",old as fn(&WindowTextSystem,&SharedString,&TextSystem,&TextRun,Pixels)->ShapedLine),("new",new),("old",old),("new",new),("old",old),("old",old)]{
 let start=stat();let wall=Instant::now();for _ in 0..iters {black_box(f(&system,black_box(&text),&generation_source,&run,size));}
 println!("{n} {label} {:.3} {:.3}", (stat()-start) as f64/iters as f64/1000.,wall.elapsed().as_secs_f64()*1e6/iters as f64);
 }
}
