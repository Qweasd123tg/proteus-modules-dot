#!/usr/bin/env python3
"""verify-command-error.py CORE_GIT PATCH CARGO_ARTIFACT_MESSAGES [RUSTC].
Capture cargo test --locked -p proteus-core --lib --no-run --message-format=json."""
from pathlib import Path
import sys,tempfile,json,subprocess as sp
root,patch,msg=map(lambda x:Path(x).resolve(),sys.argv[1:4]);cc=sys.argv[4] if len(sys.argv)>4 else 'rustc'
rev='c843285f2ecb83f71fc816ba6f5fc04bb5cfca85';f='crates/proteus-core/src/app_server/commands.rs'
old=sp.check_output(['git','-C',root,'show',rev+':'+f]).decode()
def fn(s):
 x=s.index('let result = self',s.index('CommandKind::Tool => {'));x=s.index('.await?;',x)+len('.await?;')
 end=s.index('            }\n            CommandKind::Service =>',x)
 return 'pub fn display(result: ToolResult) -> Result<CommandOutput> {'+s[x:end]+'}'
pre=r"""
use anyhow::{Result,ensure};
use proteus_contracts::{app_protocol::commands::CommandOutput,domain::{ToolResult,ToolContent}};
use std::{alloc::{System,GlobalAlloc,Layout},sync::atomic::{AtomicUsize,Ordering::Relaxed}};
static CALLS:AtomicUsize=AtomicUsize::new(0); static BYTES:AtomicUsize=AtomicUsize::new(0);
struct Meter;#[global_allocator]static M:Meter=Meter;
unsafe impl GlobalAlloc for Meter{
 unsafe fn alloc(&self,l:Layout)->*mut u8{CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(l.size(),Relaxed);unsafe{System.alloc(l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn read()->(usize,usize){(CALLS.load(Relaxed),BYTES.load(Relaxed))}
"""
tail=r"""
fn sample(func:fn(ToolResult)->Result<CommandOutput>,ok:bool,out:&str,err:Option<&str>,spare:usize)->(Vec<u8>,usize,usize){
 let buf=|s:&str|{let mut data=String::with_capacity(s.len()+spare);data.push_str(s);data};
 let result=ToolResult::new("synthetic-call".into(),ok,buf(out),vec![ToolContent::Text{text:"ignored".into()}],err.map(buf),serde_json::json!({"unused":"fixture"}));
 let a=read();let outcome=func(result);let b=read();
 let wire=match outcome{
 Ok(m)=>{let CommandOutput::Display{text}=m else{panic!()};assert!(ok);assert_eq!(text,out);serde_json::to_vec(&CommandOutput::Display{text}).unwrap()},
 Err(e)=>{assert!(!ok);assert_eq!(format!("{e:#}"),err.unwrap_or(out));assert!(e.chain().nth(1).is_none());serde_json::to_vec(&format!("{e:#}")).unwrap()}
 };
 (wire,b.0-a.0,b.1-a.1)
}
fn pair(ok:bool,out:&str,err:Option<&str>,spare:usize)->((usize,usize),(usize,usize)){
 let(a,n,k)=sample(stock::display,ok,out,err,spare);let(b,m,p)=sample(after::display,ok,out,err,spare);assert_eq!(a,b);
 assert!(n>=m && k>=p,"unexpected cost {ok} {:?} {n} {m} {k} {p}",err.is_some());
 ((n,k),(m,p))
}
fn main(){
 let mut checked=0;
 for prefix in ["","x","ошибка","a\0B","{\"reason\":42}","\n\t","⚙️🦀"]{for n in [0,1,2,32,257]{
  let text=prefix.repeat(n);let err=format!("э:{text}");
  for on in [false,true]{for answer in [None,Some(""),Some("отказ"),Some(err.as_str())]{for extra in [0,128,2048]{pair(on,&text,answer,extra);checked+=1;}}}
 }}
 println!("error + output parity: {checked} cases");
 let text="a".repeat(1024*1024);
 println!("1 MiB output, no explicit error, failed: {:?}",pair(false,&text,None,0));
 println!("1 MiB output, explicit tiny error, failed: {:?}",pair(false,&text,Some("oops"),0));
 println!("1 MiB explicit error, failed: {:?}",pair(false,"",Some(&text),0));
 println!("1 MiB output, successful: {:?}",pair(true,&text,None,0));
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);p=d/f;p.parent.mkdir(parents=True);p.write_text(old);sp.run(['git','apply',patch],cwd=d,check=True)
 s=d/'main.rs';s.write_text(pre+'\nmod stock {use super::*;'+fn(old)+'}\nmod after {use super::*;'+fn(p.read_text())+'}\n'+tail)
 names={'anyhow','serde_json','proteus_contracts'};libs={}
 for l in msg.read_text().splitlines():
  m=json.loads(l);name=m.get('target',{}).get('name')
  if m.get('reason')=='compiler-artifact' and name in names:libs[name]=next(f for f in m['filenames'] if f.endswith('.rlib'))
 assert libs.keys()==names;cmd=[cc,'--edition=2024','-L','dependency='+str(Path(libs['anyhow']).parent)]
 for name,path in libs.items():cmd+=['--extern',name+'='+path]
 sp.run(cmd+[s,'-o',d/'verify'],check=True)
 import os
 sp.run([d/'verify'],env={**os.environ,'RUST_LIB_BACKTRACE':'0','RUST_BACKTRACE':'0'},check=True)
