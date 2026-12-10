#!/usr/bin/env python3
"""Extract the two real walk bodies and compare result, truncation and allocator requests."""
import os,pathlib,sys,tempfile,subprocess
core,patch,rustc=sys.argv[1:]
p='crates/proteus-core/src/app_server/http/workspace/search.rs'
pin='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
base=subprocess.check_output(['git','-C',core,'show',pin+':'+p],text=True)
def extract(s):
    return s[s.index('fn walk(root:'):s.index('\n/// Every term must match')]
with tempfile.TemporaryDirectory() as tmp:
    d=pathlib.Path(tmp); src=d/p; src.parent.mkdir(parents=True); src.write_text(base)
    subprocess.run(['git','apply',os.path.abspath(patch)],cwd=d,check=True)
    templ=r'''
use std::{alloc::{GlobalAlloc,Layout,System},fs,path::{Path,PathBuf},sync::atomic::{AtomicUsize,Ordering::Relaxed}};
const MAX_WALK_ENTRIES:usize=50_000;
struct Count;
static N:AtomicUsize=AtomicUsize::new(0); static B:AtomicUsize=AtomicUsize::new(0);
#[global_allocator] static ALLOC:Count=Count;
unsafe impl GlobalAlloc for Count {
    unsafe fn alloc(&self,l:Layout)->*mut u8 { N.fetch_add(1,Relaxed); B.fetch_add(l.size(),Relaxed); unsafe{System.alloc(l)} }
    unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{N.fetch_add(1,Relaxed); B.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
}
mod before {use super::*; PUB_BASE}
mod after {use super::*; PUB_PATCHED}
fn sample(f:fn(&Path)->(Vec<String>, bool),p:&Path)->((Vec<String>,bool),usize,usize){
    N.store(0,Relaxed);B.store(0,Relaxed);let value=f(p);
    (value,N.load(Relaxed),B.load(Relaxed))
}
fn main(){
    let root=PathBuf::from(std::env::args_os().nth(1).unwrap());
    for arg in std::env::args().skip(2) {
        let p=root.join(&arg);
        let (a,n,b)=sample(before::walk,&p);
        let (c,m,z)=sample(after::walk,&p);
        assert_eq!(a,c,"{arg}: includes traversal order");
        let ca:usize=a.0.iter().map(String::capacity).sum();
        let cc:usize=c.0.iter().map(String::capacity).sum();
        let mut normalized=c.0;normalized.sort();
        match arg.as_str() {
            "empty"|"missing" => assert!(normalized.is_empty() && !c.1),
            "flat"|"deep" => assert_eq!((normalized.len(),c.1),(1024,false)),
            "mixed" => assert_eq!(normalized,[".hidden","dir/nested","dir/подпапка/🧪","gitfile/.git","link","one"]),
            "budget" => assert_eq!((normalized.len(),c.1),(50_000,true)),
            _ => panic!("unknown")
        };
        println!("{arg}: rows={} truncated={} alloc/realloc={n}->{m} cumulative_bytes={b}->{z} returned_string_capacity={ca}->{cc}",normalized.len(),c.1);
    }
}
'''
    s=templ.replace('PUB_BASE',extract(base).replace('fn walk(', 'pub(super) fn walk(',1)).replace('PUB_PATCHED',extract(src.read_text()).replace('fn walk(', 'pub(super) fn walk(',1))
    drv=d/'probe.rs';drv.write_text(s);exe=d/'probe'
    subprocess.run([rustc,'--edition','2024','-O',drv,'-o',exe],check=True)
    root=d/'fixtures';root.mkdir(); (root/'empty').mkdir()
    for q in ['flat','deep','mixed','mixed/.git','mixed/dir','mixed/dir/подпапка','mixed/gitfile']:
        (root/q).mkdir(parents=True,exist_ok=True)
    for f in ['.hidden','one','dir/nested','dir/подпапка/🧪','.git/ignored','gitfile/.git']:
        (root/'mixed'/f).touch()
    (root/'mixed'/'link').symlink_to(root/'mixed'/'dir',target_is_directory=True)
    os.close(os.open(os.fsencode(root/'mixed')+b'/invalid-\xff',os.O_CREAT,0o600))
    deep=root/'deep'/'first'/'second'/'third';deep.mkdir(parents=True)
    for i in range(1024):
        (root/'flat'/f'test-filename-{i:04}.md').touch(); (deep/f'test-filename-{i:04}.md').touch()
    # The budget case is optional: creating real directory entries is relatively expensive.
    cases=['empty','missing','flat','deep','mixed']
    if os.environ.get('W139_CHECK_CAP')=='1':
        (root/'budget').mkdir()
        for i in range(50001):
            (root/'budget'/str(i)).touch()
        cases.append('budget')
    subprocess.run([exe,root,*cases],check=True)
