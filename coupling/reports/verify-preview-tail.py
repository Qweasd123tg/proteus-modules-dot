#!/usr/bin/env python3
"""python3 verify-preview-tail.py CORE_GIT PATCH [RUSTC]"""
from pathlib import Path
import sys,subprocess as sp,tempfile
repo,patch=map(lambda p:Path(p).resolve(),sys.argv[1:3]);cc=sys.argv[3] if len(sys.argv)>3 else 'rustc'
rev='c843285f2ecb83f71fc816ba6f5fc04bb5cfca85';p='crates/proteus-session-semantics/src/session_preview.rs'
base=sp.check_output(['git','-C',repo,'show',rev+':'+p]).decode()
def excerpt(s):
 i=s.index('fn session_preview_text(text: &str)');j=s.index('#[cfg(test)]',i)
 return next(line for line in s.splitlines() if line.startswith('const PREVIEW_CHARS:'))+'\npub '+s[i:j]
main=r"""
use std::{hint::black_box,time::Instant};
fn pair(s:&str){
 let a=old::session_preview_text(s);let b=new::session_preview_text(s);
 assert_eq!(a,b);assert_eq!(a.as_ref().map(String::capacity),b.as_ref().map(String::capacity));
 let t=s.trim();let mut expected:String=t.chars().take(160).collect();
 if t.chars().count()>160{expected.push_str("...");}
 assert_eq!(b,(!t.is_empty()).then_some(expected));
}
fn timed(f:fn(&str)->Option<String>,s:&str,n:usize)->u128 {let t=Instant::now();for _ in 0..n {black_box(f(black_box(s)));}t.elapsed().as_nanos()}
fn bench(label:&str,s:&str,n:usize){
 let(mut a,mut b)=(vec![],vec![]);for i in 0..9 {if i%2==0{a.push(timed(old::session_preview_text,s,n));b.push(timed(new::session_preview_text,s,n));}
 else{b.push(timed(new::session_preview_text,s,n));a.push(timed(old::session_preview_text,s,n));}}
 a.sort();b.sort();println!("{label}: repetitions={n}; median ns per batch {} -> {}",a[4],b[4]);
}
fn main(){
 let symbols=["a","é","中","🦀","\u{301}","\t","\n"," ","\u{a0}","\u{2003}","\0"];
 let mut runs=0usize;
 for prefix in [""," x","🦀",". ","\t \t"] {for gap in [0,1,2,40,158,159,160,161,162,200]{for x in symbols{for y in symbols {
  let s=format!("{prefix}{}{x}{}{y}","界".repeat(gap),"\u{2003}".repeat(gap%11));pair(&s);runs+=1;
 }}}}
 let mut r:u64=1987;
 for i in 0..5000 {let mut s=String::new();for _ in 0..(i%330){
  r=r.wrapping_mul(6364136223846793005).wrapping_add(1);s.push_str(symbols[((r>>32)as usize)%symbols.len()]);}pair(&s);runs+=1;}
 println!("A/B and independent trim/scalar oracle: {runs} equal");
 let padding=" ".repeat(2*1024*1024);
 let wide=format!("{}{padding}","x".repeat(161));pair(&wide);bench("visible 161st then 2 MiB blanks",&wide,24);
 let blank_tail=format!("{}{padding}","x".repeat(160));pair(&blank_tail);bench("exact 160 then 2 MiB blanks",&blank_tail,24);
 let hidden=format!("{}{padding}я ","x".repeat(160));pair(&hidden);bench("160 then 2 MiB blanks then visible",&hidden,24);
 bench("short ordinary",&"x".repeat(43),50000);bench("long ordinary",&"x".repeat(4096),50000);
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);f=d/p; f.parent.mkdir(parents=True);f.write_text(base);sp.run(['git','apply',patch],cwd=d,check=True)
 mainrs=d/'main.rs';mainrs.write_text('mod old{'+excerpt(base)+'}\nmod new{'+excerpt(f.read_text())+'}\n'+main)
 sp.run([cc,'--edition=2024','-O',mainrs,'-o',d/'test'],check=True);sp.run([d/'test'],check=True)
