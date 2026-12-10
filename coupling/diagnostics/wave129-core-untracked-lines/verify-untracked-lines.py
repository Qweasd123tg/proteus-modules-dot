#!/usr/bin/env python3
"""python3 verify-untracked-lines.py /path/to/core ready.patch [/path/to/rustc]"""
from pathlib import Path
import sys,tempfile,subprocess as sp
root,patch=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
cc=sys.argv[3] if len(sys.argv)>3 else 'rustc'
rev='c9c2834229c548115a03c3abc55b3483a4ed6d70'; file='crates/proteus-core/src/app_server/http/workspace/git/stats.rs'
old=sp.check_output(['git','-C',root,'show',rev+':'+file]).decode()
def extract(s):
 c='\n'.join(x for x in s.splitlines() if x.startswith('const MAX_UNTRACKED_') or 'type LineCounts ' in x)
 assert 'MAX_UNTRACKED_FILE_BYTES' in c
 return 'use std::{fs,io::{Read,ErrorKind},path::Path};\n'+c+'\n'+s[s.index('fn count_untracked('):s.index('#[cfg(test)]',s.index('fn count_untracked('))].replace('fn count_','pub fn count_')
tail=r"""
use std::{fs,path::Path,io::{self,Read,ErrorKind}};
struct Meter<'a>{data:&'a[u8],at:usize,chunk:usize,interrupt:Option<usize>,fail:Option<usize>,calls:usize}
impl<'a> Meter<'a>{fn new(data:&'a[u8],chunk:usize,interrupt:Option<usize>,fail:Option<usize>)->Self{Self{data,at:0,chunk,interrupt,fail,calls:0}}}
impl Read for Meter<'_>{fn read(&mut self,b:&mut[u8])->io::Result<usize>{
 self.calls+=1;if self.interrupt==Some(self.at){self.interrupt=None;return Err(ErrorKind::Interrupted.into());}
 if self.fail.is_some_and(|n|self.at>=n){return Err(ErrorKind::Other.into());}
 let n=b.len().min(self.chunk).min(self.data.len()-self.at);b[..n].copy_from_slice(&self.data[self.at..self.at+n]);self.at+=n;Ok(n)
}}
fn pair(d:&[u8],c:usize,i:Option<usize>,f:Option<usize>)->(usize,usize,usize,usize){
 let mut a=Meter::new(d,c,i,f);let mut b=Meter::new(d,c,i,f);
 let ar=stock::count_text_lines(&mut a);let br=after::count_text_lines(&mut b);
 assert_eq!(ar,br);assert!(b.at<=a.at && b.calls<=a.calls);(a.at,b.at,a.calls,b.calls)
}
fn main(){
 let mut cases=0;
 for len in 0..=6 {for mut mask in 0..4usize.pow(len) {let mut d=Vec::new();for _ in 0..len{d.push([b'x',0,b'\n',0xff][mask%4]);mask/=4;}
 for c in [1,3,8192] {for i in [None,Some(0),Some(2)]{for f in [None,Some(0),Some(2)]{pair(&d,c,i,f);cases+=1;}}}}}
 for len in [8191,8192,8193,524288] {for p in [0,1,8191,8192,len-1,len] {let mut d=vec![b'\n';len];if p<len{d[p]=0;}
 for c in [4095,8192,9000]{pair(&d,c,None,None);cases+=1;}}}
 println!("stream cases={cases}");
 let mut bin=vec![b'a';524288];bin[0]=0;println!("512 KiB early binary: bytes(before,after),Read calls(before,after) {:?}",pair(&bin,8192,None,None));
 let plain=vec![b'\n';524288];println!("512 KiB text: {:?}",pair(&plain,8192,None,None));
 // Once binary is recognized, a later I/O error cannot replace the same absent line count.
 let a=|final_fn:fn(&mut Meter<'_>)->Option<(u64,u64)>,interrupt,fail|{
 let mut r=Meter::new(&bin,8192,interrupt,fail);let answer=final_fn(&mut r);(answer,r.at,r.calls)};
 let old=a(|r|stock::count_text_lines(r),None,Some(8192));let new=a(|r|after::count_text_lines(r),None,Some(8192));
 assert_eq!(old,(None,8192,2));assert_eq!(new,(None,8192,1));println!("permanent tail error after NUL: {old:?} -> {new:?}");
 let old=a(|r|stock::count_text_lines(r),Some(8192),None);let new=a(|r|after::count_text_lines(r),Some(8192),None);
 assert_eq!(old,(None,524288,66));assert_eq!(new,(None,8192,1));println!("interrupted tail after NUL: {old:?} -> {new:?}");
 let old=a(|r|stock::count_text_lines(r),None,Some(0));let new=a(|r|after::count_text_lines(r),None,Some(0));assert_eq!(old,(None,0,1));assert_eq!(old,new);

 let root=std::env::args().nth(1).unwrap();let r=Path::new(&root);fs::create_dir_all(r).unwrap();
 fs::write(r.join("binary"),&bin).unwrap();fs::write(r.join("plain"),&plain).unwrap();fs::write(r.join("small"),b"abc\n42").unwrap();fs::write(r.join("large"),vec![1;524289]).unwrap();fs::create_dir(r.join("folder")).unwrap();
 let mut checks=0;for budget in [0,6,524287,524288,524294,1048576,4194304] {for names in [
 ["binary","small","large","plain","folder","absent"], ["plain","binary","small","folder","large","absent"]] {let mut a=budget;let mut b=budget;for n in names {
 assert_eq!(stock::count_untracked(r,n,&mut a),after::count_untracked(r,n,&mut b));assert_eq!(a,b);checks+=1;}}}println!("filesystem file/budget comparisons={checks}");
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);f=d/file;f.parent.mkdir(parents=True);f.write_text(old);sp.run(['git','apply',patch],cwd=d,check=True)
 src=d/'main.rs';src.write_text('mod stock{'+extract(old)+'}\nmod after{'+extract(f.read_text())+'}\n'+tail);exe=d/'bench'
 sp.run([cc,'--edition=2024','-A','dead_code','-O',src,'-o',exe],check=True);sp.run([exe,d/'fixtures'],check=True)
