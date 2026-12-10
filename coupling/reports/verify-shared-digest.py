#!/usr/bin/env python3
"""A/B pinned production hash formatting and non-test cache path. No provider or network."""
import json,os,pathlib,subprocess,sys,tempfile
repo,patch,artifacts,rustc=sys.argv[1:]
pin='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
pre=pathlib.Path('crates/proteus-core/src')
ap=pre/'app_server/session_model.rs'; cat=pre/'process_adapters/model/catalog_cache.rs'
sel=pre/'app_server/session_selection.rs'; lib=pre/'lib.rs'; helper=pre/'digest_hex.rs'
def original(p): return subprocess.check_output(['git','-C',repo,'show',pin+':'+str(p)],text=True)
def span(s,begin,end):
 a=s.index(begin);b=s.index(end,a);return s[a:b]
def bodies(a,c,s,after=False):
 b=span(a,'fn binding(', 'pub(super) async fn stored(').strip()
 st=b.index('    Ok(',b.index('    ))?;')); tail=b[st:b.rindex('}')]
 bind='pub fn bind(bytes:&[u8])->Result<String,()> {\n'+tail+'\n}\n'
 p=span(c,'fn snapshot_path(key:', 'fn read_snapshot(').replace('fn snapshot_path','pub fn snapshot_path',1)
 f=('use crate::digest_hex::sha256;' if after else span(s,'fn sha256(bytes:', 'pub(super) fn resolved_path'))
 return 'use super::*;\n'+bind+p+f+'\npub fn choice(bytes:&[u8])->String{sha256(bytes)}'
ring=next(p for v in map(json.loads,open(artifacts)) if v.get('reason')=='compiler-artifact' and v['target']['name']=='ring' for p in v['filenames'] if p.endswith('.rlib'))
with tempfile.TemporaryDirectory() as tmp:
 d=pathlib.Path(tmp)
 for f in [ap,cat,sel,lib]:
  (d/f).parent.mkdir(parents=True,exist_ok=True);(d/f).write_text(original(f))
 before=bodies(*(original(f) for f in (ap,cat,sel)))
 subprocess.run(['git','apply',os.path.abspath(patch)],cwd=d,check=True)
 after=bodies(*((d/f).read_text() for f in (ap,cat,sel)),after=True)
 hdr='''use std::{alloc::{GlobalAlloc,Layout,System},path::PathBuf,sync::atomic::{AtomicUsize,Ordering::Relaxed}};
use ring::digest::{SHA256,digest};
struct Alloc;static N:AtomicUsize=AtomicUsize::new(0);static B:AtomicUsize=AtomicUsize::new(0);
#[global_allocator]static ALLOC:Alloc=Alloc;
unsafe impl GlobalAlloc for Alloc{
 unsafe fn alloc(&self,l:Layout)->*mut u8{N.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);unsafe{System.alloc(l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{N.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn count<T>(f:impl FnOnce()->T)->(T,(usize,usize)){N.store(0,Relaxed);B.store(0,Relaxed);let v=f();let n=N.load(Relaxed);let b=B.load(Relaxed);(v,(n,b))}'''
 main=r"""
fn main(){
 let base=PathBuf::from(std::env::args_os().nth(1).unwrap());
 for i in 0..=255_u8{
 let bytes=vec![i;usize::from(i)*3]; let (a,x)=count(||old::bind(std::hint::black_box(&bytes)).unwrap()); let (b,y)=count(||new::bind(std::hint::black_box(&bytes)).unwrap()); assert_eq!(a,b);
 assert_eq!(old::choice(&bytes),a);assert_eq!(new::choice(&bytes),b);
 let mut key=[0;32];for (n,k) in key.iter_mut().enumerate(){*k=i.wrapping_add(n as u8);}
 let (lp,u)=count(||old::snapshot_path(std::hint::black_box(&key)).unwrap());let (rp,v)=count(||new::snapshot_path(std::hint::black_box(&key)).unwrap());assert_eq!(lp,rp);
 let expected:String=key.iter().map(|byte| format!("{byte:02x}")).collect();assert_eq!(rp,base.join("proteus/model-catalog-v1").join(expected+".json"));
 if i==0 {
 println!("binding allocations / requested bytes: {x:?} -> {y:?}, snapshot_path {u:?} -> {v:?}");assert_eq!(y.0,1);assert!(x.0>=33);assert!(u.0>=v.0+32);
 std::fs::create_dir_all(lp.parent().unwrap()).unwrap();std::fs::write(&lp,b"stock marker").unwrap();assert_eq!(std::fs::read(&rp).unwrap(),b"stock marker");std::fs::write(&rp,b"new marker").unwrap();assert_eq!(std::fs::read(&lp).unwrap(),b"new marker");
 }
 }
 println!("256 binding/preference/key comparisons passed; snapshot path reads work in both directions");
}
"""
 code=hdr+'\nmod old{'+before+'}\nmod new{'+after+'}\nmod digest_hex {\n'+(d/helper).read_text()+'\n}\n'+main
 path=d/'probe.rs';path.write_text(code);exe=d/'probe';subprocess.run([rustc,'--edition','2024','-Awarnings','-O',path,'--extern','ring='+ring,'-L','dependency='+str(pathlib.Path(ring).parent),'-o',exe],check=True)
 home=d/'home';home.mkdir();cache=d/'профиль';cache.mkdir()
 for name,val,expected in [('absolute',str(cache),cache),('relative','relative',home/'.cache'),('absent',None,home/'.cache')]:
  env=dict(os.environ,HOME=str(home));env.pop('XDG_CACHE_HOME',None)
  if val is not None:env['XDG_CACHE_HOME']=val
  print(name,flush=True);subprocess.run([exe,expected],cwd=d,env=env,check=True)
