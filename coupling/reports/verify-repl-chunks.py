#!/usr/bin/env python3
"""Check exact pinned before/after REPL modules and native contracts; no TTY, timer or model."""
import json,os,pathlib,subprocess,sys,tempfile
P=pathlib.Path
repo,patch,artifacts,rustc=map(os.path.abspath,sys.argv[1:])
rev='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
src=P('crates/proteus-core/src/main/repl_render.rs')
libs={row['target']['name']:p for row in map(json.loads,open(artifacts)) if row.get('reason')=='compiler-artifact' for p in row['filenames'] if p.endswith('.rlib')}
driver=r"""
#![allow(dead_code)]
mod before;
mod after;
use std::{hint::black_box, time::Instant};
fn check(text:&str)->usize{
 let mut old=before::repl_render::assistant_output_chunks(text);
 let mut new=after::repl_render::assistant_output_chunks(text);
 let mut consumed=0; let mut chunks=0;
 loop {match(old.next(),new.next()){
 (Some((x,p)),Some((y,q)))=>{assert_eq!((x,p),(y,q));assert_eq!(x.as_ptr(),y.as_ptr());assert_eq!(x.as_ptr(),text[consumed..].as_ptr());consumed+=x.len();chunks+=1}
 ,(None,None)=>break,_=>panic!("extra or missing chunk")}}
 assert_eq!(consumed,text.len());chunks
}
#[test]fn parity(){let mut cases=0;let mut chunks=0;let mut run=|s:&str|{chunks+=check(s);cases+=1;};
 for pattern in ["a","é","界","🦀","a\né\r\n界🦀\0","é\u{301}","\n"] {
  let max:String=pattern.chars().cycle().take(8200).collect();
  let boundaries:Vec<usize>=max.char_indices().map(|(i,_)|i).chain([max.len()]).collect();
  for scalar_count in 0..=2100 {run(&max[..boundaries[scalar_count]]);}
  for &i in &boundaries {if (795..=805).contains(&i) || (7995..=8005).contains(&i) {run(&max[..i]);}}
  run(&max);
 }
 // Exercise exact byte thresholds with a varying mix of UTF-8 widths.
 for bytes in [799usize,800,801,802,1999,2000,2001,7999,8000,8001,8002] {
  for wide in [2,3,4] {let chr=match wide{2=>'é',3=>'界',_=>'🦀'};
   for wide_n in [0,1,bytes/wide/2,bytes/wide-1,bytes/wide]{let mut s=String::new();s.extend(std::iter::repeat_n(chr,wide_n));s.extend(std::iter::repeat_n('a',bytes-s.len()));run(&s);}}
 }
 println!("byte-and-pause parity: {cases} full replies, {chunks} chunks; identical pointers, pause bits and final offset");
}
type Measure=fn(&str)->usize;
macro_rules! measures{($name:ident,$full:ident,$m:ident)=>{
 #[inline(never)] fn $name(t:&str)->usize{$m::repl_render::assistant_output_chunks(t).next().map_or(0,|(s,p)|s.len()+p as usize)}
 #[inline(never)] fn $full(t:&str)->usize{$m::repl_render::assistant_output_chunks(t).fold(0,|v,(s,p)|v+s.len()+p as usize)}
};}
measures!(first_old,all_old,before);measures!(first_new,all_new,after);
fn bench(a:Measure,b:Measure,s:&str,reps:usize)->(f64,f64){
 let time=|f:Measure|{let start=Instant::now();for _ in 0..reps{black_box(black_box(f)(black_box(s)));}start.elapsed().as_nanos() as f64/reps as f64};
 let(mut x,mut y)=(vec![],vec![]);for i in 0..11{if i%2==0{x.push(time(a));y.push(time(b));}else{y.push(time(b));x.push(time(a));}}
 x.sort_by(f64::total_cmp);y.sort_by(f64::total_cmp);(x[5],y[5])
}
fn main(){for (name,ch,n) in [("short-ascii",'a',30),("short-800",'a',800),("ambiguous",'a',801),("ambiguous-long",'a',8000),("ambiguous-mid",'界',1000),("long-ascii",'a',16000),("long-wide",'🦀',5000)] {
 let s:String=std::iter::repeat_n(ch,n).collect();let(a,b)=bench(first_old,first_new,&s,18000);let(c,d)=bench(all_old,all_new,&s,(400000/n).clamp(40,2000));
 println!("{name}: {} bytes; first-chunk {:.1} -> {:.1} ns; all chunks {:.1} -> {:.1} ns",s.len(),a,b,c,d);
}}
"""
with tempfile.TemporaryDirectory() as td:
 d=P(td)
 for ver in ['before','after']:
    base=d/ver;raw=base/src;raw.parent.mkdir(parents=True);raw.write_bytes(subprocess.check_output(['git','-C',repo,'show',rev+':'+str(src)]))
    if ver=='after':subprocess.run(['git','apply','--check',patch],cwd=base,check=True);subprocess.run(['git','apply',patch],cwd=base,check=True)
    (base/'repl_render.rs').write_bytes(raw.read_bytes())
    # pub(super) in the production module remains unchanged; expose only this test shim.
    (base/'mod.rs').write_text('mod repl_render_impl {include!("repl_render.rs");} pub(super) mod repl_render { pub(in crate) fn assistant_output_chunks(t:&str)->impl Iterator<Item=(&str,bool)>{super::repl_render_impl::assistant_output_chunks(t)} }')
 (d/'driver.rs').write_text(driver)
 args=[rustc,'--edition=2024','-O','-Awarnings','-L','dependency='+str(P(libs['anyhow']).parent)]
 for name in ['anyhow','proteus_contracts','serde_json']:args+=['--extern',name+'='+libs[name]]
 for mode in ['test','run']:
    subprocess.run(args+(['--test'] if mode=='test' else [])+['driver.rs','-o',mode],cwd=d,check=True)
    subprocess.run([str(d/mode)]+(['--test-threads=1','--nocapture'] if mode=='test' else []),cwd=d,check=True)
