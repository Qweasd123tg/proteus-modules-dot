#!/usr/bin/env python3
"""python3 verify-card-key.py CORE_GIT PATCH CARGO_ARTIFACT_MESSAGES [RUSTC]
Capture cargo test --locked -p proteus-core --lib --no-run --message-format=json first."""
import subprocess as sp,tempfile,json,sys
from pathlib import Path
root,patch,messages=map(lambda x:Path(x).resolve(),sys.argv[1:4]);cc=sys.argv[4] if len(sys.argv)>4 else 'rustc'
rev='c843285f2ecb83f71fc816ba6f5fc04bb5cfca85'
dpath='crates/proteus-core/src/app_server/'
file=dpath+'turn_progress.rs'
def src(name):return sp.check_output(['git','-C',root,'show',rev+':'+name]).decode()
def variant(text):return text.replace('mod text;','mod text {\n'+src(dpath+'turn_progress/text.rs')+'\n}')+fixture
pre=r"""
#![allow(dead_code)]
use proteus_contracts::{domain,model_standard};
use std::{alloc::{System,GlobalAlloc,Layout},sync::atomic::{AtomicUsize,Ordering::Relaxed}};
static CALLS:AtomicUsize=AtomicUsize::new(0);static BYTES:AtomicUsize=AtomicUsize::new(0);
struct Alloc;#[global_allocator]static MEASURE:Alloc=Alloc;
unsafe impl GlobalAlloc for Alloc{
 unsafe fn alloc(&self,l:Layout)->*mut u8 {CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(l.size(),Relaxed);unsafe{System.alloc(l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn read()->(usize,usize){(CALLS.load(Relaxed),BYTES.load(Relaxed))}
"""
fixture=r"""
fn row(owner:ThreadId,kind:u8,seeded:usize)->Option<AppTranscriptMessage>{
 if kind==0 {return None}
 let owner=if kind==3{ThreadId::nil()}else{owner};
 let mut row=TurnProgress::user_message(String::new(),None);
 row.subagent=Some(AppTranscriptSubagent{
  child_thread_id:owner.to_string(),session:None,role:"synthetic".into(),description:None,
  status:if kind==2{"done"}else{"running"}.into(),iterations:None,
  tools:(0..seeded).map(|n|AppTranscriptTool{
   parent_call_id:None,terminal:None,effective_args:None,call_id:format!("seed-{n}"),name:"display".into(),
   args:serde_json::Value::Null,status:if n%3==2{"done"}else{"running"}.into(),result:None,metadata:serde_json::Value::Null,
  }).collect(),
 });Some(row)
}
pub fn sample(seed:u128,root_state:u8,fg:u8,bg:u8,seeded:usize,n:usize,distinct:bool)->(Vec<u8>,usize,usize){
 let id=ThreadId::from_u128(seed.wrapping_mul(0xaefa172637ab) ^ 0x1216c83c91eb01ab81830100000abcde);
 let mut p=TurnProgress{turn_thread_id:match root_state{0=>None,1=>Some(ThreadId::nil()),_=>Some(id)},..Default::default()};
 p.messages.extend(row(id,fg,seeded));p.background_subagents.extend(row(id,bg,seeded));
 let call=ToolCall::new("view","inert",serde_json::json!({"k":seed.to_string()}));
 let unique=if distinct {(0..n).map(|i|ToolCall::new(format!("view-{i}"),"inert",serde_json::json!({"k":seed.to_string()}))).collect::<Vec<_>>()}else{vec![]};
 let a=crate::read();
 for i in 0..n {p.append_tool_call(id,if distinct{&unique[i]}else{&call},Some("parent"),17);}
 let b=crate::read();let data=serde_json::to_vec(&(p.messages,p.background_subagents,p.first_possible_stream)).unwrap();
 (data,b.0-a.0,b.1-a.1)
}
"""
main=r"""
fn main(){
 let mut count=0;
 for seed in [0,1,18,227,u128::MAX] {for root in 0..3 {for fg in 0..4 {for bg in 0..4 {for seeded in [0,63,64] {
 let (left,a,b)=app_server::old::sample(seed,root,fg,bg,seeded,3,false);
 let (right,c,d)=app_server::new::sample(seed,root,fg,bg,seeded,3,false);
 assert_eq!(left,right);assert_eq!((a-c,b-d),if root==2{(0,0)}else{(3,108)});count+=1;
 }}}}}
 println!("projection scenarios={count}, snapshots byte-identical");
 let (data,a,b)=app_server::old::sample(4,1,1,0,0,8192,false);
 let (other,c,d)=app_server::new::sample(4,1,1,0,0,8192,false);
 assert_eq!(data,other);assert_eq!((a-c,b-d),(8192,8192*36));
 println!("8192 notifications for one child call: allocations & cumulative bytes ({a},{b}) -> ({c},{d})");
 let (data,a,b)=app_server::old::sample(4,1,1,0,0,512,true);
 let (other,c,d)=app_server::new::sample(4,1,1,0,0,512,true);
 assert_eq!(data,other);assert_eq!((a-c,b-d),(512,512*36));
 println!("512 different child cards: allocations & cumulative bytes ({a},{b}) -> ({c},{d})");
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);f=d/file;f.parent.mkdir(parents=True);f.write_text(src(file));sp.run(['git','apply',patch],cwd=d,check=True)
 a=d/'main.rs'
 a.write_text(pre+'\nmod app_server{mod transcript{pub use proteus_contracts::app_protocol::{AppTranscriptMessage,AppTranscriptSubagent,AppTranscriptTool};}\nmod text_delta{\n'+src(dpath+'text_delta.rs')+'}\npub mod old{\n'+variant(src(file))+'}\npub mod new{\n'+variant(f.read_text())+'}}\n'+main)
 names={'proteus_contracts','serde_json','serde','bytes','proteus_session_semantics'}; libs={}
 for l in messages.read_text().splitlines():
  m=json.loads(l);name=m.get('target',{}).get('name')
  if m.get('reason')=='compiler-artifact' and name in names: libs[name]=next(f for f in m['filenames'] if f.endswith('.rlib'))
 assert libs.keys()==names,libs.keys(); dep=Path(libs['proteus_contracts']).parent
 cmd=[cc,'--edition=2024','-L','dependency='+str(dep)]
 for name,path in libs.items():cmd+=['--extern',name+'='+path]
 sp.run(cmd+[a,'-o',d/'check'],check=True);sp.run([d/'check'],check=True)
