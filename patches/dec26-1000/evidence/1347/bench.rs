#![allow(dead_code)]
#[path="old/draft.rs"]mod old;
#[path="new/draft.rs"]mod new;
use std::{time::Instant,hint::black_box};
fn fixture(n:usize,kind:usize)->(String,usize){
 let source=match kind {0=>"ascii text ",1=>"Текст 🦀 mixed 世界 ",2=>"ß",_=>"🦀"};
 let mut text=if kind==2{"Я".to_owned()+&"ascii text ".repeat(n/11)}else{source.repeat(n.div_ceil(source.len()))};
 text.truncate(text.floor_char_boundary(n.min(text.len())));
 // Keep a small ASCII composition region after the long prefix.
 let base=text.encode_utf16().count();text.push_str("composition area finish.");(text,base)
}
fn ev(base:usize,mode:usize,swap:usize)->String{
 let (a,b,m,n,x,y,part)=match mode{
 0=>(base+8+swap,base+8+swap,base+4,base+12,0,0,""),
 1=>(base+8+swap,base+8+swap,base+4,base+12,base+4,base+5,if swap==0{"o"}else{"a"}),
 2=>(5+swap,5+swap,3,10,0,0,""),
 3=>(base+8+swap,base+8+swap,0,0,0,0,""),
 _=>(base+8,3+swap,base+4,base+12,0,0,""),
 };format!("7:{a}:{b}:{m}:{n}:{x}:{y}:{part}")
}
macro_rules! run {($m:ident,$f:ident)=>{#[inline(never)]fn $f(text:&str,events:&[String;2],iters:usize)->(u128,usize,usize,usize){
 let mut d=$m::Draft::default();d.paste(text.to_owned());let t=Instant::now();let mut sum=0;
 for i in 0..iters{assert!(d.apply_proxy_edit(7,black_box(&events[i%2])));sum+=black_box(d.head());}
 (t.elapsed().as_nanos(),sum,d.text_revision() as usize,d.marked.as_ref().map_or(0,|r|r.start+r.end))
}}}
run!(old,run_old);run!(new,run_new);
fn main(){
 let arg=std::env::args().nth(1).unwrap_or_default();let aa=std::env::args().any(|s|s=="aa");
 for (name,n,k,m,iters) in [
 ("64k-ascii",65536,0,0,2000),("64k-mixed",65536,1,0,1000),("64k-ascii-tail",65536,2,0,1000),
 ("1m-mixed",1_048_576,1,0,100),("1m-unicode",1_048_576,3,0,100),
 ("1m-mixed-edit",1_048_576,1,1,70),("64k-ascii-edit",65536,0,1,1000),
 ("ordinary-small",40,0,0,50000),("ordinary-small-edit",40,0,1,20000),
 ("large-near",65536,1,2,50000),("large-no-mark",65536,1,3,1000),("large-wide",65536,1,4,700)]{
 if !arg.is_empty()&&!arg.split(',').any(|v|v==name){continue;}
 let (text,base)=fixture(n,k);let events=[ev(base,m,0),ev(base,m,1)];
 let x=run_old(&text,&events,2);let y=run_new(&text,&events,2);assert_eq!((x.1,x.2,x.3),(y.1,y.2,y.3),"{name}");
 for j in 0..7{for v in if j%2==0{[false,true,true,false]}else{[true,false,false,true]}{let(a,b,c,d)=if v&&!aa{run_new(&text,&events,iters)}else{run_old(&text,&events,iters)};println!("{name} {j} {} {:.3} {b} {c} {d}",v as usize,a as f64/iters as f64)}}
 }
}
