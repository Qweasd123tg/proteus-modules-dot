#!/usr/bin/env python3
"""Usage: python3 verify-workspace-rank.py CORE_CHECKOUT READY_PATCH [RUSTC]. No Cargo dependencies."""
from pathlib import Path
import os, subprocess as sub, sys, tempfile
base,patch=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
rustc=sys.argv[3] if len(sys.argv)>3 else 'rustc'
rev='afbc6f9443d2487b1e52d23d9ef2d70ae11b3a8a'
file='crates/proteus-core/src/app_server/http/workspace/search.rs'
def git(path): return sub.check_output(['git','-C',base,'show',rev+':'+path]).decode()
base_source=git(file)
row=git(file.replace('workspace/search.rs','workspace.rs'))
row=row[row.index('pub(super) struct WorkspaceEntry'):row.index('impl Serialize for WorkspaceEntry')].replace('pub(super) struct','struct')
pre=r'''
use std::{cmp::Ordering,collections::{BTreeSet,BinaryHeap},fs,path::{Path,PathBuf}, alloc::{GlobalAlloc,System,Layout},sync::atomic::{AtomicU64,Ordering::Relaxed}};
struct Count; static ALLOC:AtomicU64=AtomicU64::new(0);static BYTES:AtomicU64=AtomicU64::new(0);
#[global_allocator] static GLOBAL:Count=Count;
unsafe impl GlobalAlloc for Count{
 unsafe fn alloc(&self,l:Layout)->*mut u8{ALLOC.fetch_add(1,Relaxed);BYTES.fetch_add(l.size() as u64,Relaxed);unsafe{System.alloc(l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{ALLOC.fetch_add(1,Relaxed);BYTES.fetch_add(n as u64,Relaxed);unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
#[derive(Debug,PartialEq,Eq)]
'''
def body(t):
 ranges=[('const MAX_RESULTS:', 'const MAX_WALK_ENTRIES:'),('fn terms(', 'pub(crate) fn search('),("fn rank<'a>(",'/// Non-directory entries'),('fn score(', '#[cfg(test)]')]
 return '\n'.join(t[t.index(a):t.index(b,t.index(a))].strip() for a,b in ranges).replace("fn rank<'a>(","pub fn rank<'a>(").replace('fn terms(','pub fn terms(')
tail=r'''
fn sample<R>(f:impl FnOnce()->R)->(R,u64,u64){let ac=ALLOC.load(Relaxed);let by=BYTES.load(Relaxed);let out=f();(out,ALLOC.load(Relaxed)-ac,BYTES.load(Relaxed)-by)}
fn main(){
 let root=PathBuf::from(std::env::args().nth(1).unwrap());fs::create_dir_all(&root).unwrap();
 fs::create_dir(root.join("dir")).unwrap();fs::write(root.join("dir/entry"),b"ok").unwrap();
 #[cfg(unix)] std::os::unix::fs::symlink("no-object",root.join("dangling")).unwrap();
 let mut candidates=vec!["dir","dir/entry","dangling","dir/nonexistent","δοκιμή","x/xx/a"].into_iter().map(str::to_owned).collect::<Vec<_>>();
 for n in 0..256 {let s=format!("searchable-{n:04}-fixture.md");fs::write(root.join(&s),b"ok").unwrap();candidates.push(s);}
 let missing=(0..8192).map(|n|format!("missing-{n:05}-file-that-used-to-be-present.txt")).collect::<Vec<_>>();
 let mut all=0;
 for (root_index,r) in [&root, &root.join("."), &root.join("dir").join("..")].into_iter().enumerate() {
 for (group,paths) in [("regular",&candidates),("empty",&vec![]),("deleted",&missing)] {
 for q in ["search","a","fixture","entry","dangling","missing","İ","seq m", ""] {
 for truncated in [false,true] {
 let terms=stock::terms(q);
 let (b,bc,bb)=sample(||stock::rank(r,&terms,paths.iter().map(String::as_str),truncated));
 let (a,ac,ab)=sample(||after::rank(r,&terms,paths.iter().map(String::as_str),truncated));
 assert_eq!(b,a,"{r:?}, {group}, {q}, {truncated}"); all+=1;
 if root_index==0 && !truncated && ((q=="search"&&group=="regular")||(q=="missing"&&group=="deleted")||(q=="search"&&group=="empty")){println!("{group} paths={} out={} allocations={bc}->{ac} requested_bytes={bb}->{ab}",paths.len(),a.0.len());}
 }}}}
 println!("native-parity={all}");
}
'''
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);p=d/file;p.parent.mkdir(parents=True);p.write_text(base_source);sub.run(['git','apply',patch],cwd=d,check=True)
 src=d/'main.rs';src.write_text(pre+row+'mod stock{use super::*;\n'+body(base_source)+'}\nmod after{use super::*;\n'+body(p.read_text())+'}\n'+tail)
 exe=d/'bench';sub.run([rustc,'--edition=2024','-A','dead_code','-O',src,'-o',exe],check=True)
 sub.run([exe,d/'скрытый каталог'],check=True)
