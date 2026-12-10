#!/usr/bin/env python3
"""Verify typed copy vs Arc-borrow JSON/allocator, pinned Core. Usage: CORE_GIT PATCH CARGO_JSONL [rustc]"""
from pathlib import Path
import subprocess as sp,sys,json,tempfile
repo,patch,msgs=[Path(x).resolve() for x in sys.argv[1:4]];cc=sys.argv[4] if len(sys.argv)>4 else 'rustc'
pin='c843285f2ecb83f71fc816ba6f5fc04bb5cfca85'
def src(p): return sp.check_output(['git','-C',repo,'show',pin+':'+p],text=True)
p='crates/proteus-core/src/'
typ=src(p+'core/assembly/types.rs')
cat=src(p+'core/module_catalog.rs').split('#[derive(Debug, Clone, serde::Serialize)]\npub struct ModuleCatalogEntrySummary {',1)[1].split('\n}',1)[0]
head=r"""
#![allow(dead_code)]
use proteus_contracts::{domain,contracts};
use std::{alloc::{GlobalAlloc,System,Layout},sync::{Arc,atomic::{AtomicUsize,Ordering::Relaxed}}};
struct A; static C:AtomicUsize=AtomicUsize::new(0);static B:AtomicUsize=AtomicUsize::new(0);
#[global_allocator] static AL:A=A;
unsafe impl GlobalAlloc for A {
unsafe fn alloc(&self,l:Layout)->*mut u8{C.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);unsafe{System.alloc(l)}}
unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{C.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn sample()->(usize,usize){(C.load(Relaxed),B.load(Relaxed))}
mod core {
use crate::domain::ModuleManifest;
// The actual plan stores only a serde-skipped Arc<AppConfig>: its Clone is an Arc increment.
#[derive(Debug)] pub struct AppConfig;
#[derive(Debug,Clone,serde::Serialize)] pub struct ModuleCatalogEntrySummary {
"""
body=r"""
 pub fn example(visible:usize, hidden:usize, text:&str, invalid:bool)->AssemblyPlan{
   use crate::domain::{ModuleKind,ModuleManifest};
   #[cfg(unix)] use std::os::unix::ffi::OsStringExt;
   let mut cwd=PathBuf::from("/fixture");
   #[cfg(unix)] if invalid {cwd=std::ffi::OsString::from_vec(vec![255]).into()}
   AssemblyPlan{ schema_version:ASSEMBLY_PLAN_SCHEMA_VERSION,profile:text.into(),cwd,config_files:vec![],config_path:None,model:None,
     permission_mode:PermissionMode::Normal,
     components:(0..visible).map(|i|AssemblyComponentPlan{id:format!("m-{i}"),command:text.into(),exports:vec![]}).collect(),slots:vec![],
     hooks:vec![],tools:AssemblyToolsPlan{requested:vec![],mcp_servers:vec![],agent_control_surface:"task".into()},checks:vec![],
     config:Arc::new(AppConfig),active_modules:Default::default(),
     catalog_entries:(0..hidden).map(|i|ModuleCatalogEntrySummary{slot:"view".into(),id:format!("m-{i}"),manifest:ModuleManifest::process("display",ModuleKind::Context,"view/v1",&[text])}).collect() }
 }
}
}
fn run(p:&Arc<core::ty::AssemblyPlan>, cloned:bool)->(Result<Vec<u8>,String>,usize,usize){
 let (a,b)=sample();
 let out=if cloned {serde_json::to_vec(&(**p).clone())}else{let p=Arc::clone(p);serde_json::to_vec(&*p)}.map_err(|e|e.to_string());
 let (c,d)=sample();(out,c-a,d-b)
}
fn main(){
 let mut n=0;
 for v in [0,1,13] {for h in [0,1,34] {for s in ["","header","café:🦀","\n\r\"\\"] {for bad in [false,true]{
 let p=Arc::new(core::ty::example(v,h,s,bad));let a=run(&p,true);let b=run(&p,false);
 assert_eq!(a.0,b.0); assert!(a.1>b.1); n+=1;
 }}}}
 println!("{n} result bytes/serialization errors equal");
 for (v,h) in [(0,0),(32,32),(32,2048)] {
   let p=Arc::new(core::ty::example(v,h,"normal/module",false));let a=run(&p,true);let b=run(&p,false);
   assert_eq!(a.0,b.0);println!("{v} visible and {h} skipped; response bytes={}; alloc/realloc calls {} -> {}; requested bytes {} -> {}",a.0.unwrap().len(),a.1,b.1,a.2,b.2);
 }
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp); path=p+'app_server/http/reads.rs';f=d/path;f.parent.mkdir(parents=True);f.write_text(src(path))
 sp.run(['git','apply','--include='+path,patch],cwd=d,check=True)
 assert '&server.assembly_plan().await' in src(path) and 'json_response(StatusCode::OK, &snapshot.assembly_plan)' in f.read_text()
 assert 'pub(super) fn json_response' in src(p+'app_server/http/responses.rs') and 'match serde_json::to_vec(body)' in src(p+'app_server/http/responses.rs')
 rs=d/'p.rs';rs.write_text(head+cat+'\n}\npub mod ty {\n'+typ+body)
 names={'proteus_contracts','serde_json','serde'};libs={}
 for line in msgs.read_text().splitlines():
  j=json.loads(line);n=j.get('target',{}).get('name')
  if n in names and j.get('reason')=='compiler-artifact':libs[n]=next(f for f in j['filenames'] if f.endswith('.rlib'))
 assert libs.keys()==names
 cmd=[cc,'--edition=2024','-L','dependency='+str(Path(libs['serde']).parent)]
 for n,f in libs.items():cmd+=['--extern',n+'='+f]
 sp.run(cmd+[rs,'-o',d/'p'],check=True);sp.run([d/'p'],check=True)
