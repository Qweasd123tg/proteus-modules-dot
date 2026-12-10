#!/usr/bin/env python3
"""Compare actual target method bodies with an inert emitter; only ordinary temp paths."""
import json,os,pathlib,subprocess,sys,tempfile
repo,patch,artifacts,rustc=sys.argv[1:]; pin='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
r=pathlib.Path('crates/proteus-core/src/app_server/http/state.rs')
ts=pathlib.Path('crates/proteus-core/src/app_server/http/tests/sse.rs')
kp=pathlib.Path('crates/proteus-core/src/core/session_store/path_identity.rs')
def git(p): return subprocess.check_output(['git','-C',repo,'show',f'{pin}:{p}'],text=True)
def outer(s,a,b): return s[s.index(a):s.index(b,s.index(a))]
def impl(s):
 return outer(s,'    pub(super) async fn server_for_session_dir','    pub(super) async fn all_servers')+outer(s,'    pub(super) async fn emit_session_activity_for_dir','    pub(super) async fn emit_session_activity_for_server')
def module(s):
 return '''use super::*;
pub(super) struct HttpAppState{ pub(super) session_servers:Roster, pub(super) activity_events:Cell<Option<(u8,PathBuf)>> }
impl HttpAppState {'''+impl(s)+'}\n'+s[s.index('pub(super) fn session_key(session_dir:'):]
lib=next(p for v in map(json.loads,open(artifacts)) if v.get('reason')=='compiler-artifact' and v['target']['name']=='anyhow' for p in v['filenames'] if p.endswith('.rlib'))
with tempfile.TemporaryDirectory() as tmp:
 d=pathlib.Path(tmp)
 for p in (r,ts): (d/p).parent.mkdir(parents=True,exist_ok=True); (d/p).write_text(git(p))
 before=(d/r).read_text();subprocess.run(['git','apply',os.path.abspath(patch)],cwd=d,check=True)
 code=r'''
use std::{alloc::{GlobalAlloc,Layout,System},cell::Cell,borrow::Cow,collections::HashMap,path::{Path,PathBuf},
 future::Future,task::{Context,Poll,Waker},sync::atomic::{AtomicUsize,Ordering::Relaxed}};
struct Count; static N:AtomicUsize=AtomicUsize::new(0); static B:AtomicUsize=AtomicUsize::new(0); static KEYS:AtomicUsize=AtomicUsize::new(0);static FS:AtomicUsize=AtomicUsize::new(0);
#[global_allocator] static ALLOC:Count=Count;
unsafe impl GlobalAlloc for Count{
 unsafe fn alloc(&self,l:Layout)->*mut u8 {N.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);unsafe{System.alloc(l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{N.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
mod core { ORIGINAL_CANON
pub(crate) fn canonicalize_session_dir_ref(p:&Path)->anyhow::Result<PathBuf>{super::KEYS.fetch_add(1,super::Relaxed);canonicalize_unmaterialized_path(p)}
}
type AppServerHandle = u8;
struct Roster(HashMap<PathBuf,u8>);
impl Roster{async fn lock(&self)->&HashMap<PathBuf,u8>{&self.0}}
async fn publish_activity(events:&Cell<Option<(u8,PathBuf)>>,server:&u8,path:PathBuf){events.set(Some((*server,path)))}
fn complete<T>(f:impl Future<Output=T>)->T{let mut f=std::pin::pin!(f); match f.as_mut().poll(&mut Context::from_waker(Waker::noop())){Poll::Ready(x)=>x,_=>panic!("unexpected yield")}}
mod before{BEFORE}
mod after{AFTER}
fn run(f:impl FnOnce())->(usize,usize,usize,usize){for n in [&N,&B,&KEYS,&FS]{n.store(0,Relaxed);}f();(KEYS.load(Relaxed),FS.load(Relaxed),N.load(Relaxed),B.load(Relaxed))}
fn main(){
 let root=PathBuf::from(std::env::args_os().nth(1).unwrap());let root=root.canonicalize().unwrap();let existing=root.join("existing");std::fs::create_dir(&existing).unwrap();let missing=root.join("draft/nested/session");let other=root.join("unknown");
 let map=HashMap::from([(existing.clone(),17),(missing.clone(),41)]);
 let a=before::HttpAppState{session_servers:Roster(map.clone()),activity_events:Cell::new(None)};
 let b=after::HttpAppState{session_servers:Roster(map),activity_events:Cell::new(None)};
 for (label,path,value) in [("existing",existing.clone(),Some((17,existing.clone()))),("current-dir",existing.join("."),Some((17,existing.clone()))),("draft",missing.clone(),Some((41,missing.clone()))),("unknown",other,None)] {
  let x=run(||complete(a.emit_session_activity_for_dir(&path))); let y=run(||complete(b.emit_session_activity_for_dir(&path))); assert_eq!(a.activity_events.take(),value);assert_eq!(b.activity_events.take(),value);
  assert_eq!((x.0,y.0),if value.is_some(){(2,1)}else{(1,1)});println!("{label}: publish calls/fs/alloc/requested bytes {x:?} -> {y:?}");
  let x=run(||assert_eq!(complete(a.server_for_session_dir(&path)),value.as_ref().map(|v|v.0)));let y=run(||assert_eq!(complete(b.server_for_session_dir(&path)),value.as_ref().map(|v|v.0)));println!("{label}: lookup calls/fs/alloc/requested bytes {x:?} -> {y:?}");
 };assert!(!missing.exists());
}
'''
 canon=git(kp).split('#[cfg(test)]')[0]; needle='match std::fs::canonicalize(ancestor)';assert needle in canon;canon=canon.replace(needle,'super::FS.fetch_add(1,super::Relaxed);\n        '+needle)
 code=code.replace('ORIGINAL_CANON',canon).replace('BEFORE',module(before)).replace('AFTER',module((d/r).read_text()))
 rs=d/'probe.rs';rs.write_text(code);exe=d/'probe';subprocess.run([rustc,'-Awarnings','--edition','2024','-O',rs,'--extern',f'anyhow={lib}','-L','dependency='+str(pathlib.Path(lib).parent),'-o',exe],check=True)
 root=d/'fixtures';root.mkdir();subprocess.run([exe,root],check=True)
