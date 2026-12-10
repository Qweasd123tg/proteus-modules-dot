#!/usr/bin/env python3
"""verify-analysis-previews.py CORE_GIT PATCH CARGO_ARTIFACT_MESSAGES [RUSTC]
CARGO_ARTIFACT_MESSAGES: output of cargo test --locked -p proteus-core --lib --no-run --message-format=json
"""
import json,subprocess as sp,sys,tempfile
from pathlib import Path
root,patch,msg=map(lambda a:Path(a).resolve(),sys.argv[1:4])
rustc=sys.argv[4] if len(sys.argv)>4 else 'rustc'
rev='c9c2834229c548115a03c3abc55b3483a4ed6d70'
file='crates/proteus-core/src/app_server/http/analysis.rs'
tests=file[:-3]+'/tests.rs'
def source(f):return sp.check_output(['git','-C',root,'show',rev+':'+f]).decode()
def projection(s):
    # Only the projection and its exact helpers; journal types are the real Proteus crate.
    return 'use super::*;\n'+s[s.index('fn project(\n'):s.index('#[cfg(test)]')].replace('fn project(\n','pub fn project(\n',1)
pre=r"""
use anyhow::{Result,anyhow};
use proteus_contracts::{app_protocol::analysis::*,contracts,domain::*,storage::journal::*};
use std::{collections::HashMap,path::PathBuf,alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicUsize,Ordering::Relaxed}};
struct Count;
#[global_allocator] static ALLOC:Count=Count;
static CALLS:AtomicUsize=AtomicUsize::new(0);
static BYTES:AtomicUsize=AtomicUsize::new(0);
unsafe impl GlobalAlloc for Count {
 unsafe fn alloc(&self,s:Layout)->*mut u8 {CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(s.size(),Relaxed);unsafe{System.alloc(s)}}
 unsafe fn realloc(&self,p:*mut u8,s:Layout,n:usize)->*mut u8{CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(n,Relaxed);unsafe{System.realloc(p,s,n)}}
 unsafe fn dealloc(&self,p:*mut u8,s:Layout){unsafe{System.dealloc(p,s)}}
}
"""
tail=r"""
fn turn(n:usize)->TurnId{TurnId::from_u128(n as u128+123)}
fn fixture(prompts:&[String],spare:usize)->Vec<JournalRecord>{
 let id=turn(80000);let mut v=vec![];
 for (n,p) in prompts.iter().enumerate(){
 let mut s=String::with_capacity(p.len()+spare);s.push_str(p);
 for entry in [
 JournalEntry::TurnOpened(TurnOpened{task:AgentTask::new(s,PathBuf::from(".")),intent:None,
   base_history_revision:n as u64,module_epoch:3,config_snapshot:serde_json::Value::Null}),
 JournalEntry::TurnSettled(TurnSettled{status:TurnSettlementStatus::Success,output:None,error:None})]{
 v.push(JournalRecord{schema_version:JOURNAL_SCHEMA_VERSION,record_id:new_record_id(),session_seq:1+v.len() as u64,
 timestamp_ms:v.len() as i64,session_id:id,execution_id:None,thread_id:Some(turn(90000)),turn_id:Some(turn(n)),entry});}}
 v
}
fn before()->(usize,usize){(CALLS.load(Relaxed),BYTES.load(Relaxed))}
fn cost(start:(usize,usize))->(usize,usize){let (calls,bytes)=before();(calls-start.0,bytes-start.1)}
fn check(p:&[String],spare:usize,requested:Option<TurnId>)->((usize,usize),(usize,usize)){
 let old=fixture(p,spare);let new=fixture(p,spare);
 let start=before();let a=stock::project(turn(80000),old,requested);let ca=cost(start);
 let start=before();let b=after::project(turn(80000),new,requested);let cb=cost(start);
 match(a,b){
 (Ok(a),Ok(b))=>{
 assert_eq!(serde_json::to_vec(&a).unwrap(),serde_json::to_vec(&b).unwrap());
 for (i,x) in b.turns.iter().enumerate(){assert_eq!(x.prompt_preview,p[i].chars().take(180).collect::<String>());assert_eq!(x.prompt_preview.len(),x.prompt_preview.capacity());}
 if let Some(s)=b.selected {let i=s.turn_id.as_u128() as usize-123;assert_eq!(s.task.text,p[i]);}
 },
 (Err(a),Err(b))=>assert_eq!(format!("{a:#}"),format!("{b:#}")), _=>panic!("different outcome")}
 assert!(ca.0>=cb.0 && ca.1>=cb.1);
 (ca,cb)
}
fn main(){
 let mut runs=0;
 for &n in &[0,1,2,17,179,180,181,719,721,2048] {for unit in ["a","я","中","🦀","x🙂","\n\t"] {
 let p=vec![unit.repeat(n),format!("{}tail","Ж".repeat(n)),String::from("latest")];
 for extra in [0,8,8192]{for sel in [None,Some(turn(0)),Some(turn(1)),Some(turn(2)),Some(turn(99))]{check(&p,extra,sel);runs+=1;}}
 }}
 check(&[],0,None);check(&[],0,Some(turn(4)));runs+=2;
 println!("real projection: {runs} byte-identical JSON or matching-error cases");
 let p=vec!["s".repeat(80);4096];let (a,b)=check(&p,0,None);
 assert_eq!((a.0-b.0,a.1-b.1),(4095,4095*80));
 println!("4096 complete 80-byte prompts, one selected: projection alloc/realloc calls + requested bytes {a:?} -> {b:?}");
 // Ensure that short JSON-decoded texts actually have capacity == len on this build.
 let mut exact=0;for s in ["hi","hello world","январь","🦀","a\nb"] {
 let data=serde_json::to_vec(&AgentTask::new(s,PathBuf::from("."))).unwrap();
 let t:AgentTask=serde_json::from_slice(&data).unwrap();assert_eq!(t.text,s);exact+=usize::from(t.text.len()==t.text.capacity());}
 println!("serde JSON decoded AgentTask exact-fit: {exact}/5");assert_eq!(exact,5);
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp)
 for f in [file,tests]:
    p=d/f;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(source(f))
 sp.run(['git','apply',patch],cwd=d,check=True)
 main=d/'main.rs';main.write_text(pre+'\nmod stock{'+projection(source(file))+'}\nmod after{'+projection((d/file).read_text())+'}\n'+tail)
 libs={}
 for line in msg.read_text().splitlines():
    a=json.loads(line);name=a.get('target',{}).get('name')
    if a.get('reason')=='compiler-artifact' and name in ['anyhow','serde_json','proteus_contracts']:
        libs[name]=next(x for x in a['filenames'] if x.endswith('.rlib'))
 assert len(libs)==3
 cmd=[rustc,'--edition=2024','-C','debuginfo=0','-L','dependency='+str(Path(libs['anyhow']).parent)]
 for name,path in libs.items():cmd+=['--extern',name+'='+path]
 sp.run(cmd+[str(main),'-o',str(d/'bench')],check=True);sp.run([d/'bench'],check=True)
