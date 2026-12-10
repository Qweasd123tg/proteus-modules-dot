#!/usr/bin/env python3
"""python3 verify-context-cache.py /path/to/Core /path/to/ready.patch [/path/to/rustc]"""
from pathlib import Path
import tempfile,sys,subprocess as sp
root,patch=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
cc=sys.argv[3] if len(sys.argv)>3 else "rustc"
rev="c9c2834229c548115a03c3abc55b3483a4ed6d70"
fn="crates/proteus-core/src/app_server/context_map/telemetry/cache.rs"
old=sp.check_output(["git","-C",root,"show",rev+":"+fn]).decode()
pre=r"""
use std::{path::Path,sync::Arc};
#[derive(Debug)] struct Telemetry {tag:usize,weight:usize}
mod domain {pub type SessionId=u128;}
mod json_size {pub(crate) fn encoded_len(t:&crate::Telemetry,limit:usize)->Option<usize>{(t.weight<=limit).then_some(t.weight)}}
"""
extra=r"""
use std::sync::atomic::{AtomicU64,Ordering::Relaxed};
static CHECKS:AtomicU64=AtomicU64::new(0);
pub fn checks()->u64 {CHECKS.swap(0,Relaxed)}
pub fn clean(){*cache().lock().unwrap()=Cache::default();checks();}
pub fn state()->(usize,Vec<(String,Option<u128>,Option<PathBuf>,[u64;7],usize,usize)>){
 let c=cache().lock().unwrap();(c.bytes,c.entries.iter().map(|e|(e.key.path.to_string_lossy().into_owned(),e.key.session_id,e.key.session_dir.clone(),e.source.identity,e.telemetry.tag,e.bytes)).collect())
}
pub fn put(path:&Path,id:Option<u128>,dir:Option<&Path>,stamp:u64,tag:usize,weight:usize){insert((path,id,dir),SourceStamp{identity:[stamp;7]},Arc::new(Telemetry{tag,weight}));}
pub fn read(path:&Path,id:Option<u128>,dir:Option<&Path>,stamp:u64)->Option<Arc<Telemetry>> {get((path,id,dir),&SourceStamp{identity:[stamp;7]})}
"""
def variant(src):
 k="    fn scope(&self) -> Scope<'_> {"
 assert src.count(k)==1
 return src.replace(k,k+'\n        CHECKS.fetch_add(1,Relaxed);')+extra
tail=r"""
fn main(){
 let paths:Vec<_>=(0..20).map(|i|format!("/scope/log{i}")).collect();
 let p=Path::new(&paths[0]); let mut n=12345u64;
 for i in 0..128 {stock::put(p,Some(i),None,1,i as usize,160);after::put(p,Some(i),None,1,i as usize,160);}
 assert_eq!(stock::state(),after::state());stock::checks();after::checks();
 let mr=Some(127);let first=after::read(p,mr,None,1).unwrap();let orig=stock::read(p,mr,None,1).unwrap();
 for _ in 1..8192 {assert!(Arc::ptr_eq(&first,&after::read(p,mr,None,1).unwrap()));assert!(Arc::ptr_eq(&orig,&stock::read(p,mr,None,1).unwrap()));}
 println!("same live MRU lookup comparisons={} -> {}",stock::checks(),after::checks());
 assert_eq!(stock::state(),after::state()); assert_eq!(stock::read(p,mr,None,2).map(|t|t.tag),after::read(p,mr,None,2).map(|t|t.tag));
 assert_eq!(stock::state(),after::state());
 for round in 0..4 {stock::clean();after::clean();
 for i in 0..4096{n=n.wrapping_mul(6364136223846793005).wrapping_add(1);
 let path=Path::new(&paths[((n>>33) as usize)%(if round%2==0{3}else{20})]);
 let scope=(n>>51)%22;let id=(scope%8!=0).then_some(scope as u128);let dir=(scope%3==0).then_some(Path::new("/alias"));let stamp=(n>>49)%3;
 if n%4!=0 {let weight=match ((n>>32)%17,round) {(0,_)=>1_048_577,(1,2|3)=>1_048_576,_=>80};stock::put(path,id,dir,stamp,i,weight);after::put(path,id,dir,stamp,i,weight);}
 else {let a=stock::read(path,id,dir,stamp).map(|t|t.tag);let b=after::read(path,id,dir,stamp).map(|t|t.tag);assert_eq!(a,b);}
 assert_eq!(stock::state(),after::state());}}
 println!("mixed traces: 16384 states equivalent incl order, identity, usage, weight & contents");
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);p=d/fn;p.parent.mkdir(parents=True);p.write_text(old)
 sp.run(["git","apply",patch],cwd=d,check=True)
 src=d/"main.rs";src.write_text(pre+"mod stock {"+variant(old)+"}\nmod after {"+variant(p.read_text())+"}\n"+tail)
 exe=d/"proof";sp.run([cc,"-A","dead_code","--edition=2024","-O",src,"-o",exe],check=True);sp.run([exe],check=True)
