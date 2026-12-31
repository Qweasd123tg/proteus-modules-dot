mod git_support;
mod command;
use std::{path::Path,ffi::OsStr,hint::black_box};
const MAX_BYTES:usize=512*1024;
fn read(root:&Path,branch:bool)->anyhow::Result<command::Output>{
 let mut args=command::os(&["status","--porcelain=v2"]);
 if branch{args.push(OsStr::new("--branch"));}
 args.extend(command::os(&["-z","--untracked-files=all","--ignore-submodules=all","--","."]));
 command::read(root,&args,MAX_BYTES)
}
fn body(bytes:&[u8])->&[u8]{
 let mut left=bytes;
 while left.starts_with(b"# branch.") {
  let Some(end)=left.iter().position(|&b|b==0)else{return &[];};left=&left[end+1..];
 }
 left
}
fn main(){
 let a:Vec<_>=std::env::args().collect();let root=Path::new(&a[1]);let mode=&a[2];let n=a[3].parse().unwrap();
 if mode=="check"{
 let p=read(root,false);let b=read(root,true);
 match(p,b){
  (Ok(p),Ok(b))=>{let rows=body(&b.bytes);println!("plain {} {} {} branch {} {} {} header {} rows_equal {}",p.success,p.truncated,p.bytes.len(),b.success,b.truncated,b.bytes.len(),b.bytes.len()-rows.len(),rows==p.bytes);if !p.truncated&&!b.truncated&&p.success&&b.success{assert_eq!(rows,p.bytes);}},
  (Err(p),Err(b))=>{println!("errors {} / {}",p,b);assert_eq!(format!("{p:#}"),format!("{b:#}"));},
  _=>panic!("different command failure"),
 }
 return;
 }
 let t=std::time::Instant::now();
 for _ in 0..n{
  if mode=="both"{let p=read(root,false).unwrap();assert!(p.success||p.truncated);black_box(p);}
  let b=read(root,true).unwrap();assert!(b.success||b.truncated);black_box(body(&b.bytes));black_box(b);
 }
 println!("ns_per={}",t.elapsed().as_nanos()/n as u128);
}
