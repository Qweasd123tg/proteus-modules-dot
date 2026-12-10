#!/usr/bin/env python3
"""Exact commit parent projections, controlled Git stdout; only reads supplied Git checkout and patch."""
import pathlib,subprocess,tempfile,sys,os
repo,patch,rustc=sys.argv[1:]
sha='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
r=pathlib.Path('crates/proteus-core/src/app_server/http/workspace/git/show.rs')
t=pathlib.Path('crates/proteus-core/src/app_server/http/tests/workspace_git_history.rs')
def git(p):return subprocess.check_output(['git','-C',repo,'show',f'{sha}:{p}'],text=True)
def span(s,a,b):
 i=s.index(a);return s[i:s.index(b,i)]
def part(s,diff):
 s=span(s,'pub(crate) fn '+('commit_diff(' if diff else 'commit_details('),'///')
 i=s.index('    let (top, hash,'); k=s.index(')?;',i)+3; call=s[i:k]
 selected=next(line for line in s.splitlines() if 'let base = ' in line)
 pre='pub(super) fn '+('file' if diff else 'detail')+'(data:&[u8])->Result<(Vec<String>,String,usize,usize)>{let root=Path::new(".");let hash="1234";let _in=data; start();\n'
 # Supply the already captured parent stdout, leaving the actual caller projections in place.
 call=call.replace('resolve(root, hash','resolve(root, hash, data')
 return pre+call+'\n'+selected+'\nlet (n,b)=stop();let result=base.to_string();\nOk(('+('Vec::new()' if diff else 'parents')+',result,n,b))\n}\n'
def module(s):
 st=span(s,'fn resolve','fn commit_worktree')
 signature=st[:st.index(' {')].replace('hash: &str,','hash: &str, data:&[u8],') if 'project_parents:' in st else st[:st.index(' {')].replace('hash: &str)', 'hash: &str,data:&[u8])')
 proj=span(st,'    let parents =','    Ok((top, full, parents))')
 base=span(s,'fn diff_base' if 'fn diff_base' in s else 'fn base(', 'fn files(')
 return 'use super::*;\n'+signature+'{let output=Out{bytes:data};'+proj+'Ok((PathBuf::new(),String::new(),parents))}\n'+base+part(s,False)+part(s,True)
pre=r"""
use std::{alloc::{GlobalAlloc,Layout,System},path::{Path,PathBuf},borrow::Cow,sync::atomic::{AtomicUsize,Ordering::Relaxed}};
type Result<T>=std::result::Result<T,()>;struct Out<'a>{bytes:&'a [u8]}
fn empty_tree(_: &Path)->Result<String>{Ok("ROOT".into())}
struct Count;
#[global_allocator]static ALLOC:Count=Count;static N:AtomicUsize=AtomicUsize::new(0);static B:AtomicUsize=AtomicUsize::new(0);
unsafe impl GlobalAlloc for Count{
unsafe fn alloc(&self,l:Layout)->*mut u8{N.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);unsafe{System.alloc(l)}}
unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{N.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn start(){N.store(0,Relaxed);B.store(0,Relaxed)}
fn stop()->(usize,usize){(N.load(Relaxed),B.load(Relaxed))}
"""
main=r"""
fn main(){
 let mut cases=0;
 for width in [40,64] {for count in [0,1,2,8,64,256] {for separator in [" ","\t","\u{2002}"]{
 let ids:Vec<String>=(0..count).map(|i|format!("{i:0width$x}")).collect();
 let s=ids.join(separator)+"\n";
 for (which,b,a) in [("file",before::file as fn(&[u8])->_,after::file as fn(&[u8])->_),("detail",before::detail as fn(&[u8])->_,after::detail as fn(&[u8])->_)]{
 let (l,lb,x,y)=b(s.as_bytes()).unwrap();let (r,rb,u,v)=a(s.as_bytes()).unwrap();assert_eq!((l.as_slice(),lb.as_str()),(r.as_slice(),rb.as_str()));
 if which=="detail"{assert_eq!(l,ids);}assert_eq!(lb,ids.first().map_or("ROOT",String::as_str));
 if which=="file" && count!=0{assert_eq!(u,1);assert!(x>=count+2)}
 if separator==" " && width==40 {println!("{which} parents={count}: {x}/{y} -> {u}/{v}");}
 cases+=1;
 }}}}
 println!("{cases} comparisons, same ordered parents / first-parent or root base");
}
""".replace('before::file as fn(&[u8])->_','before::file as F').replace('after::file as fn(&[u8])->_','after::file as F').replace('before::detail as fn(&[u8])->_','before::detail as F').replace('after::detail as fn(&[u8])->_','after::detail as F').replace('fn main()', 'type F=fn(&[u8])->Result<(Vec<String>,String,usize,usize)>;fn main()')
with tempfile.TemporaryDirectory() as temp:
 d=pathlib.Path(temp);old=git(r)
 for p in [r,t]:
  (d/p).parent.mkdir(parents=True,exist_ok=True);(d/p).write_text(git(p))
 subprocess.run(['git','apply',os.path.abspath(patch)],cwd=d,check=True)
 code=pre+'\nmod before{'+module(old)+'}\nmod after{'+module((d/r).read_text())+'}\n'+main
 src=d/'probe.rs';src.write_text(code);out=d/'probe';subprocess.run([rustc,'-Awarnings','--edition','2024','-O',src,'-o',out],check=True);subprocess.run([out],check=True)
