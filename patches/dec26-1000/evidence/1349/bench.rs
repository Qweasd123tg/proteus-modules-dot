#![allow(dead_code)]
extern crate alacritty_terminal;
#[path="new/crates/terminal/src/screen.rs"] mod screen;
#[path="new/crates/terminal/src/alacritty_screen.rs"] mod alacritty_screen;
#[path="old/crates/terminal/src/alacritty_screen.rs"] mod baseline;
#[derive(Clone,Copy)]struct Grid{pub columns:usize,pub rows:usize}
impl alacritty_terminal::grid::Dimensions for Grid{fn total_lines(&self)->usize{self.rows}fn screen_lines(&self)->usize{self.rows}fn columns(&self)->usize{self.columns}}
fn main(){
 use alacritty_terminal::{event::VoidListener,term::Term,vte::ansi::Processor};
 use std::{hint::black_box,time::Instant};
 let args:Vec<_>=std::env::args().collect();
 let after=args[1]=="after";let rows=args[2].parse::<usize>().unwrap();let cols=args[3].parse::<usize>().unwrap();let scenario=&args[4];let style=args[5]=="style";let n=args[6].parse::<usize>().unwrap();
 let mut term=Term::new(Default::default(),&Grid{rows,columns:cols},VoidListener);
 let mut parser:Processor=Processor::new();
 let mut full=String::new();
 for y in 1..=rows {full.push_str(&format!("\x1b[{y};1H"));for x in 0..cols-1 {if style{full.push_str(if x%2==0{"\x1b[31m"}else{"\x1b[32m"})}full.push('a');}}
 full.push_str("\x1b[0m\x1b[1;1H");
 parser.advance(&mut term,full.as_bytes());
 let mut cache=alacritty_screen::Frames::default();
 let base=screen::Base::DEFAULT;
 let mut current=if after{cache.snapshot(&mut term,base)}else{baseline::snapshot(&term,base)};
 let pss=||std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|l|l.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse::<u64>().unwrap();
 let startmem=pss();
 let mut elapsed=std::time::Duration::ZERO;
 for i in 0..n{
  match scenario.as_str(){
   "dirty"=>{parser.advance(&mut term,if i%2==0{b"\x1b[2;1HX"}else{b"\x1b[2;1HY"});}
   "cursor"=>{parser.advance(&mut term,if i%2==0{b"\x1b[2;1H"}else{b"\x1b[2;2H"});}
   "all"=>{parser.advance(&mut term,b"\x1b[2J");parser.advance(&mut term,full.as_bytes());}
   _=>{}
  }
  let start=Instant::now();
  current=if after{cache.snapshot(&mut term,base)}else{baseline::snapshot(&term,base)};
  black_box(&current);
  elapsed+=start.elapsed();
 }
 println!("{},{},{},{},{},{:.3},{},{}",args[1],rows,cols,scenario,args[5],elapsed.as_secs_f64()*1e6/n as f64,startmem,pss());
}
