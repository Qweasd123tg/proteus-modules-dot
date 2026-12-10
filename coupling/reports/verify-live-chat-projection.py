#!/usr/bin/env python3
"""verify-projection.py STOCK_CORE_CHECKOUT PATCHED_CORE_CHECKOUT. Needs rustc in PATH."""
import os,re,subprocess,sys,tempfile
from pathlib import Path
root1, root2 = map(Path,sys.argv[1:])
def method(s,marker):
    start=s.index(marker)
    i=s.index('{',start)
    n=1
    for j in range(i+1,len(s)):
        n+=(s[j]=='{')-(s[j]=='}')
        if not n: return s[start:j+1]

def run(root,tmp,name):
    core=root/'crates/proteus-core/src'
    http=(core/'app_server/http/sessions.rs').read_text()
    row=method(http,'async fn known_session_summary(')
    read=method((core/'app_server.rs').read_text(),'pub fn session_dir_path(')
    store=method((core/'core/runtime.rs').read_text(),'pub(crate) fn session_store(')
    path=method((core/'core/runtime.rs').read_text(),'pub fn session_dir(&self)')
    start=http.index('        let Some(',http.index('for (session_key, server) in &live'))
    end=http.index('\n    }\n    summaries.sort_by',start)
    fallback=http[start:end]
    rust=PRE+'\nimpl Runtime {\n'+store+'\n'+path+'\n}\nimpl AppServerHandle {\n'+read+'\n}\n'+row+'\n'+WRAP.replace('// FALLBACK',fallback)+'\n'+MAIN
    src=tmp/(name+'.rs'); out=tmp/name
    src.write_text(rust)
    subprocess.run([os.environ.get('RUSTC','rustc'),'--edition','2024','-Awarnings',str(src),'-o',str(out)],check=True)
    return subprocess.check_output([out],text=True).splitlines()

PRE=r"""
use std::{alloc::{GlobalAlloc,Layout,System},future::Future,path::{Path,PathBuf},cell::Cell,task::{Context,Poll,Waker}};
type Result<T> = std::result::Result<T,()>;
struct Alloc;
thread_local!{static COUNT:Cell<Option<usize>>=const{Cell::new(None)};}
unsafe impl GlobalAlloc for Alloc {
 unsafe fn alloc(&self,l:Layout)->*mut u8{if l.size()==257{COUNT.with(|c| c.set(c.get().map(|x|x+1)));} unsafe{System.alloc(l)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
#[global_allocator] static A:Alloc=Alloc;
struct SessionStore{dir:PathBuf}
impl SessionStore{fn session_dir(&self)->&Path{&self.dir}fn parent_session_id(&self)->Option<u64>{Some(63)}fn descriptor_updated_at_ms(&self)->Option<u64>{Some(777)}}
struct Session{session_store:Option<SessionStore>}
struct Runtime{session:Session}
struct Events(bool);impl Events{fn has_resident_transcript_rows(&self)->bool{self.0}}
type AppSessionActivity=bool;
struct AppServerHandle{runtime:Runtime,fresh_http_session:bool,events:Events,fail:bool}
impl AppServerHandle{fn session_id(&self)->u64{43}fn cwd_path(&self)->&Path{Path::new("/ws")}async fn transcript_summary(&self)->Result<(usize,Option<String>)>{if self.fail{Err(())}else{Ok((5,Some("fallback".into())))}}}
fn resident_session_summary(_: &AppServerHandle)->(usize,Option<String>){(3,Some("resident".into()))}
#[derive(Debug)] struct AppSessionSummary{dir:PathBuf,id:u64,cwd:PathBuf,count:usize,stamp:Option<u64>,preview:Option<String>,act:bool,parent_session_id:Option<u64>}
impl AppSessionSummary {
 fn new(dir:PathBuf,id:u64,cwd:PathBuf,count:usize,stamp:Option<u64>,preview:Option<String>)->Self{Self{dir,id,cwd,count,stamp,preview,act:false,parent_session_id:None}}
 fn with_activity(mut self,act:bool)->Self{self.act=act;self}
}
struct State;impl State{async fn activity_for_server(&self,_:&AppServerHandle)->AppSessionActivity{true}}
"""
WRAP=r"""
async fn list(server:&AppServerHandle,display_only:bool)->Result<Vec<AppSessionSummary>>{
 let state=State; let mut summaries=Vec::new();
 for server in [server] {
 // FALLBACK
 }
 Ok(summaries)
}
"""
MAIN=r"""
fn main(){
 for (id,present,fresh,has_rows,display,fail) in [
 (0,true,true,false,true,false),(1,true,true,true,true,false),(2,true,true,true,false,false),
 (3,true,true,true,false,true),(4,false,false,true,true,false),(5,true,false,false,true,false),
 (6,true,false,false,false,false),
 ]{
 let server=AppServerHandle{runtime:Runtime{session:Session{session_store:present.then(||SessionStore{dir:("/".to_string()+&"s/".repeat(126)+"leaf").into()})}},fresh_http_session:fresh,events:Events(has_rows),fail};
 let mut cx=Context::from_waker(Waker::noop()); let mut fut=std::pin::pin!(list(&server,display));
 COUNT.with(|c|c.set(Some(0)));
 let Poll::Ready(out)=fut.as_mut().poll(&mut cx) else{panic!()};
 let count=COUNT.with(|c|c.take().unwrap());
 println!("{id} {count} {out:?}");
 }
}
"""
with tempfile.TemporaryDirectory() as t:
 a=run(root1,Path(t),'stock'); b=run(root2,Path(t),'changed')
 expected=[(1,0),(2,1),(2,1),(1,0),(0,0),(2,1),(2,1)]
 for l,r,want in zip(a,b,expected,strict=True):
    i,x,old=l.split(' ',2); j,y,new=r.split(' ',2)
    assert i==j and old==new and (int(x),int(y))==want,(l,r)
    print(f'{i}: {x} -> {y}; result identical')
