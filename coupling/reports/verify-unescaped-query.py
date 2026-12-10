#!/usr/bin/env python3
"""Compile exact stock/patch query module and ordinary search/log parameter consumers. No service or network."""
import os,tempfile,subprocess,pathlib,sys,json
repo,patch,artifacts,rustc=sys.argv[1:]
sha='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
root=pathlib.Path('crates/proteus-core/src/app_server/http')
q=root/'query.rs'
def git(p):return subprocess.check_output(['git','-C',repo,'show',sha+':'+str(p)],text=True)
def section(s,a,b):i=s.index(a);return s[i:s.index(b,i)]
lib=next(p for v in map(json.loads,open(artifacts)) if v.get('reason')=='compiler-artifact' and v['target']['name']=='anyhow' for p in v['filenames'] if p.endswith('.rlib'))
common=section(git(root/'workspace/search.rs'),'pub(crate) fn query_text','fn terms(')+section(git(root/'workspace/routes.rs'),'fn log_query','pub(crate) async fn post')
common=common.replace('fn log_query','pub(super) fn log_query')
mod='''
use anyhow::{Result,Context,ensure};
use super::git;
#[path="FILENAME"] pub(super) mod query;
use query::{query_params,query_params_for};
pub(super) use query::percent_decode_query_value as decoder;
'''
# The inner module exports a pub(super) routine to its own parent; a simple shim keeps that signature.
mod=mod.replace('pub(super) use query::percent_decode_query_value as decoder;', '''pub(super) fn decoder(s:&str)->Result<String>{query::percent_decode_query_value(s)}
pub(super) fn pair(s:&str)->Result<[Option<String>;2]>{query_params(Some(s),["provider","model"])}''')
body=r"""
use std::{hint::black_box,time::Instant};
mod git{pub const DEFAULT_LOG_ENTRIES:usize=50;#[derive(Debug,PartialEq)]pub struct LogQuery{pub limit:usize,pub skip:usize,pub all:bool}}
fn des<T>(s:anyhow::Result<T>)->Result<T,(String,Vec<u8>,usize,Option<usize>)>{
 s.map_err(|e|{
 let err=e.downcast_ref::<std::string::FromUtf8Error>();(format!("{e:#}"),err.map(|e|e.as_bytes().to_vec()).unwrap_or_default(),err.map(|e|e.utf8_error().valid_up_to()).unwrap_or(0),err.and_then(|e|e.utf8_error().error_len()))})
}
fn chk(s:&str){assert_eq!(des(before::decoder(s)),des(after::decoder(s)),"{s:?}");}
#[test] fn lexical_parity(){checks();}
#[test] fn property_seeds(){for (s,r) in [("+"," "),("x%zz+%","x%zz %"),("%F0%9F%A6%80","🦀"),("abc","abc"),("","")]{assert_eq!(before::decoder(s).unwrap(),r);assert_eq!(after::decoder(s).unwrap(),r);}}
fn checks(){
 let alphabet=["","+","%","0","2","F","g","a","/", "é", "🦀", "\u{0000}", "%C3", "%A9"];
 let mut count=0;for a in alphabet{for b in alphabet{for c in alphabet{for d in alphabet{
 chk(&format!("{a}{b}{c}{d}"));count+=1;
 }}}}
 for i in 0..=255{for prefix in ["","abc","путь/","🦀+"]{chk(&format!("{prefix}%{i:02X}"));count+=1;}}
 let mut routes=0;let vals=["","5","%32","true","f+g","имя","%D0%B0","%FF","%Z","+%"];let keys=["q","provider","model","skip","limit","all","extra","%71"];
 for a in keys{for b in keys{for x in vals{for y in vals{
 let q=format!("{a}={x}&{b}={y}");assert_eq!(des(before::query_text(Some(&q))),des(after::query_text(Some(&q))));
 assert_eq!(des(before::log_query(Some(&q))),des(after::log_query(Some(&q))));
 assert_eq!(des(before::pair(&q)),des(after::pair(&q)));
 routes+=3;
 }}}}
 println!("{count} lexical outcomes and {routes} ordinary search/log/provider+model parameter outcomes (including exact output bytes and error precedence)");
}
fn bench(f:fn(&str)->anyhow::Result<String>,v:&str,n:usize)->u128{
 let t=Instant::now();let mut sum=0;for _ in 0..n{sum+=black_box(f(black_box(v)).unwrap()).len();}black_box(sum);t.elapsed().as_nanos()
}
fn main(){
 checks();
 for (name,v) in [
 ("numeric","50".into()),("short-plain","src/main.rs".into()),
 ("ascii-1024","a".repeat(1024)),("utf8-1024","é".repeat(512)),
 ("late-escape","a".repeat(1020)+"%2B"),("early-escape","%2B".to_owned()+&"a".repeat(1020)),
 ("dense-escape","%2B".repeat(341)),("short-escape","%2B".into()),("plus-only","a+".repeat(512))]{
 let n=(4*1024*1024/v.len()).clamp(100,120000);
 let mut a=Vec::new();let mut b=Vec::new();
 for i in 0..9{if i%2==0{a.push(bench(before::decoder,&v,n));b.push(bench(after::decoder,&v,n));}else{b.push(bench(after::decoder,&v,n));a.push(bench(before::decoder,&v,n));}}
 a.sort();b.sort();println!("{name} {} bytes; {n} iterations; medians {:.1} -> {:.1} ns/call",v.len(),a[4]as f64/n as f64,b[4]as f64/n as f64);
 }
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=pathlib.Path(tmp);(d/q).parent.mkdir(parents=True);(d/q).write_text(git(q));(d/'stock.rs').write_text(git(q));subprocess.run(['git','apply',os.path.abspath(patch)],cwd=d,check=True)
 (d/'after.rs').write_text((d/q).read_text());(d/'src.rs').write_text(body+'\nmod before{'+mod.replace('FILENAME',str(d/'stock.rs'))+common+'}\nmod after{'+mod.replace('FILENAME',str(d/'after.rs'))+common+'}')
 opts=[rustc,'--edition','2024','-O','-Awarnings',d/'src.rs','--extern','anyhow='+lib,'-L','dependency='+str(pathlib.Path(lib).parent)]
 subprocess.run(opts+['--test','-o',d/'tests'],check=True);subprocess.run([d/'tests'],check=True)
 subprocess.run(opts+['-o',d/'bench'],check=True);subprocess.run([d/'bench'],check=True)
