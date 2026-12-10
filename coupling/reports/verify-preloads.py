#!/usr/bin/env python3
"""Usage: python3 verify-preloads.py CORE_GIT READY_PATCH [rustc]. Pure std Rust; no registry or GUI."""
import subprocess as sp,sys,tempfile
from pathlib import Path
pin='c843285f2ecb83f71fc816ba6f5fc04bb5cfca85';file='crates/proteus-core/src/app_server/config_summary.rs'
old=sp.check_output(['git','-C',str(Path(sys.argv[1]).resolve()),'show',pin+':'+file]).decode()
patch=Path(sys.argv[2]).resolve()
def method(s):
 start=s.index('            let snapshot = snapshot.clone();',s.index('if matches!(catalog, CatalogScope::Local) {'))
 end=s.index('            .await;',start)
 block=s[start:end].rstrip()+';'
 return 'fn run(snapshot: &Arc<Snapshot>,model_ref:&Option<Profile>) {let config=snapshot.assembly_plan.config();\n'+block+'\n}'
head=r"""
#![allow(unused_variables)]
use std::{alloc::{GlobalAlloc,System,Layout},collections::BTreeMap,cell::{Cell,RefCell},sync::{Arc,atomic::{AtomicUsize,Ordering::Relaxed}}};
struct A; static C:AtomicUsize=AtomicUsize::new(0);static B:AtomicUsize=AtomicUsize::new(0);
#[global_allocator] static AL:A=A;
unsafe impl GlobalAlloc for A{
unsafe fn alloc(&self,l:Layout)->*mut u8{C.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);unsafe{System.alloc(l)}}
unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{C.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn allocs()->(usize,usize){(C.load(Relaxed),B.load(Relaxed))}
mod tokio{pub mod task{pub fn spawn_blocking(f:impl FnOnce()){f()}}}
struct Profile{provider:String}
struct Config{providers:BTreeMap<String,Profile>}
struct Plan(Config);impl Plan{fn config(&self)->&Config{&self.0}}
#[derive(Default)]struct Recorder{seen:RefCell<Vec<String>>,record:Cell<bool>,calls:Cell<usize>}
impl Recorder{fn preload_model_catalog(&self,provider:&str){self.calls.set(self.calls.get()+1);if self.record.get(){self.seen.borrow_mut().push(provider.into())}}}
struct Snapshot{registry:Recorder,assembly_plan:Plan}
fn init(values:&[String])->Arc<Snapshot>{Arc::new(Snapshot{registry:Default::default(),assembly_plan:Plan(Config{providers:values.iter().enumerate().map(|(i,v)|(format!("alias-{i:07}"),Profile{provider:v.clone()})).collect()})})}
"""
main=r"""
fn counts(f:fn(&Arc<Snapshot>,&Option<Profile>),s:&Arc<Snapshot>,act:&Option<Profile>)->(usize,usize,usize){
 s.registry.record.set(false);s.registry.calls.set(0);
 let(a,b)=allocs();f(s,act);let(c,d)=allocs();(s.registry.calls.get(),c-a,d-b)
}
fn main(){
 let names=["","B","b","читатель","alt🎨"];let mut cases=0;
 for length in 0..=5 {for seed in 0..names.len().pow(length as u32) {let mut y=seed;let vals:Vec<_>=(0..length).map(|_|{let k=y%names.len();y/=names.len();names[k].to_owned()}).collect();
  let s=init(&vals);s.registry.record.set(true);
  for v in names.iter().copied().chain(["external"]).map(Some).chain([None]){
   let a=v.map(|s|Profile{provider:s.into()});base(&s,&a);let old=s.registry.seen.take();new(&s,&a);let after=s.registry.seen.take();
   let mut expected=vals.clone();if let Some(v)=v{expected.push(v.into())}expected.sort();expected.dedup();
   assert_eq!(old,expected);assert_eq!(after,expected);cases+=1;
 } }}
 println!("{cases} cases, exact sorted provider call sequence matched independent oracle");
 for (n,unique) in [(0,0),(4,4),(64,4),(4096,4),(4096,4096)]{
 let vals:Vec<_>=(0..n).map(|i|format!("model-provider-{}",(i*173)%unique)).collect();
 let s=init(&vals);let a=Some(Profile{provider:"session-selected".into()});
 let (ao,ac,ab)=counts(base,&s,&a);let (bo,bc,bb)=counts(new,&s,&a);assert_eq!(ao,bo);
 println!("{n} aliases of {unique} providers and distinct active; {ao} calls; alloc/realloc {ac}->{bc}, requested bytes {ab}->{bb}");
 }
}
"""
with tempfile.TemporaryDirectory() as t:
 d=Path(t);f=d/file;f.parent.mkdir(parents=True);f.write_text(old)
 sp.run(['git','apply',str(patch)],cwd=d,check=True)
 rs=d/'test.rs';rs.write_text(head+method(old).replace('fn run(', 'fn base(')+method(f.read_text()).replace('fn run(','fn new(')+main)
 sp.run([sys.argv[3] if len(sys.argv)>3 else 'rustc','-O','--edition=2024',rs,'-o',str(d/'test')],check=True);sp.run([str(d/'test')],check=True)
