#![allow(dead_code)]
#[path="old/markup.rs"]mod old;
#[path="new/markup.rs"]mod new;
use std::{hint::black_box,sync::Arc,time::Instant};
fn source(n:usize,shape:usize,tail:&str)->String{
 let unit=match shape{0=>"The result is exactly the current output. ",1=>"The result is exactly the current output.\n\n",2=>"The result is exactly the current output.\n",3=>"The result is exactly the current output.\r\n\r\n",4=>"**Result** from the current output. ",5=>"Результат обработки действительно получен. 🐢 ",_=>"The current output has [a saved link](https://example.test).\n\n"};
 let mut s=unit.repeat(n.div_ceil(unit.len()));while s.len()>n{s.truncate(s.floor_char_boundary(n));}s.truncate(s.trim_end().len());s.push_str(tail);s
}
macro_rules! out{($m:ident,$f:ident)=>{fn $f(s:&str,streaming:bool,live:bool)->String{
 let mut c=$m::Cache::<Arc<str>>::default();let p=if live{c.live_answer(s)}else{c.answer(s,streaming)};
 match p{$m::AnswerProjection::Plain(t)=>format!("plain:{t}"),$m::AnswerProjection::SharedPlain(t)=>format!("shared:{t}"),$m::AnswerProjection::Blocks($m::Projection::Transient(t))=>format!("transient:{t:?}"),$m::AnswerProjection::Blocks($m::Projection::Retained(t))=>format!("retained:{t:?}")}
}}}
out!(old,old_out);out!(new,new_out);
macro_rules! run{($m:ident,$r:ident)=>{#[inline(never)]fn $r(s:&str,iters:usize,streaming:bool)->u128{
 let t=Instant::now(); for _ in 0..iters{
 let mut c=$m::Cache::<Arc<str>>::default();black_box(c.answer(black_box(s),streaming));}
 t.elapsed().as_nanos()
}}}
run!(old,run_old);run!(new,run_new);
fn main(){
 let args=std::env::args().collect::<Vec<_>>();
 if args.get(1).is_some_and(|s|s=="parity"){
 let mut checks=0;for shape in 0..7{for n in [4095,4096,8192,16384,22000,65536,100000]{for tail in ["**End**","[x](https://example.test)"," |","\r","\n","\n\n","\r\n","\0","\t","<x>","__","~~~","[foo]","**x** then","**x** then\n","**x** then done.", "output"]{let s=source(n,shape,tail);let x=old_out(&s,true,false);let y=new_out(&s,true,false);assert_eq!(x,y,"{shape} {n} {tail:?}");checks+=1;}}}
 for x in 0..128u8{let ch=char::from(x);let tail=format!("{ch}");let s=source(17000,0,&tail);assert_eq!(old_out(&s,false,false),new_out(&s,false,false),"byte {x}");checks+=1;}
 println!("exact full projection comparisons {checks}");return
 }
 let modes=[("8k-rich-tail",8192,0," **end**",30,true),("64k-rich-tail",65536,0," **end**",6,true),("64k-wrapped-rich-tail",65536,2," **end**",6,true),("64k-paragraph-rich-tail",65536,1," **end**",8,true),("150k-rich-tail",150000,0," **end**",6,true),("64k-early-rich",65536,4," **end**",8,true),("8k-plain",8192,0,"end",500,true),("64k-plain",65536,0,"end",30,true),("short-rich",512,0," **end**",250,true),("64k-lf",65536,2,"\n",60,true),("32k-crlf",32768,3,"\r\n",60,true),("8k-cold-rich",8192,0," **end**",100,false)];
 for (name,n,shape,tail,iters,streaming) in modes{
 if args.get(1).is_some_and(|a|!a.split(',').any(|v|v==name)){continue;}
 let s=source(n,shape,tail);assert_eq!(old_out(&s,streaming,false),new_out(&s,streaming,false));let aa=args.get(2).is_some_and(|a|a=="aa");
 for i in 0..7{for v in if i%2==0{[false,true,true,false]}else{[true,false,false,true]}{let t=if v&&!aa{run_new(&s,iters,streaming)}else{run_old(&s,iters,streaming)};println!("{name} {i} {} {:.1}",v as usize,t as f64/iters as f64);}}
 }
}
