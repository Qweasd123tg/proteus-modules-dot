#!/usr/bin/env python3
"""Compile actual Git/non-Git workspace search, full scorer and stock tests. No service or network."""
import os, tempfile, subprocess, pathlib, json, sys, shutil
repo,patch,artifacts,rustc=map(os.path.abspath,sys.argv[1:])
pin='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'; P=pathlib.Path
h=P('crates/proteus-core/src/app_server/http');p=h/'workspace/search.rs'
def src(f):return subprocess.check_output(['git','-C',repo,'show',pin+':'+str(f)],text=True)
def section(s,a,b):i=s.index(a);return s[i:s.index(b,i)]
libs={v['target']['name']:p for v in map(json.loads,open(artifacts)) if v.get('reason')=='compiler-artifact' for p in v['filenames'] if p.endswith('.rlib')}
rs=r"""
#![allow(dead_code,unused_imports)]
mod before;mod after;
use std::{hint::black_box,time::Instant,path::Path};
type F=fn(&[String],&str,&mut String)->Option<i64>;type S=fn(&Path,String)->anyhow::Result<Vec<u8>>;
fn combos(){let segments=["","a","a_b","CASE","İz","имя","é","ß","字a","🦀"];
 let q=["a","b","a/","/a","a/a","é","İ","и","Я","字","🦀","CASE","foo","aa","/","","с Z","A é"];
 let mut n=0;let mut scratch1=String::new();let mut scratch2=String::new();
 for a in segments{for b in segments{for c in segments{
 for path in [format!("{a}/{b}/{c}"),format!("{a}{b}{c}"),format!("{a}/{b}{c}")]{for query in q{
   let terms=before::terms(query);assert_eq!(terms,after::terms(query));assert_eq!(before::score(&terms,&path,&mut scratch1),after::score(&terms,&path,&mut scratch2),"{path:?} {query:?}");n+=1;
 }}}}}println!("score outcomes={n}");
}
#[test]fn scores(){combos();}
fn bench(f:F,dirs:&[String],terms:&[String],k:usize)->u128{let mut scratch=String::new();let t=Instant::now();let mut s=0;for _ in 0..k{for path in dirs{s+=black_box(f(black_box(terms),black_box(path),&mut scratch)).unwrap_or(0);}}black_box(s);t.elapsed().as_nanos()/(k*dirs.len()) as u128}
fn main(){combos();let root=std::path::PathBuf::from(std::env::args().nth(1).unwrap());
 let qs=["a","report","file","file-1","rtxx","unused","К","/R","t/n","İ","-0 .txt","ß","🦀",""];
 for dir in ["git","plain"]{for q in qs{assert_eq!(before::search(&root.join(dir),q.into()).unwrap(),after::search(&root.join(dir),q.into()).unwrap());}}println!("full Git/non-Git search response bytes matched={}",2*qs.len());

 let terms=before::terms("zz-no-match");
 for root_percent in [100,10,0]{
 let paths=(0..20000).map(|i|if i%100<root_percent{format!("package-{i:05}-overview.md")}else{format!("src/docs-{}/package-{i:05}-overview.md",i%16)}).collect::<Vec<_>>();
 let run=|f:fn(&[String],&[String])->(usize,bool)|{let t=Instant::now();for _ in 0..3{assert_eq!(black_box(f(black_box(&paths),black_box(&terms))),(0,false));}t.elapsed().as_micros()/3};
 let mut a=vec![];let mut b=vec![];for i in 0..9{if i%2==0{a.push(run(before::rank));b.push(run(after::rank));}else{b.push(run(after::rank));a.push(run(before::rank));}}a.sort();b.sort();
 println!("rank-20k no-match root_percent={root_percent} us: {} -> {}",a[4],b[4]);}
 for (shape,query) in [("nested","unmatched"),("flat","not-present"),("nested","name"),("nested","report"),("nested","src"),("nested","mod/"),("flat","subtree"),("nested","stmd"),("nested","f"),("deep","fn"),("deep","xyz"),("unicode","İ"),("unicode","🦀"),("nested","file name")]{
 let dirs=(0..1024).map(|i|match shape{"flat"=>format!("app-subtree-file-{i:04}.rs"),"deep"=>format!("{}fn/{i:04}/app.rs","x/".repeat(30)),"unicode"=>format!("Pkg/путь-{i:04}/штатİ-report-🦀.rs"),_=>format!("src/mod/{i:04}/subfolder/filename-report-{i}.rs")}).collect::<Vec<_>>();
 let ts=before::terms(query);let mut a=vec![];let mut b=vec![];for i in 0..7{if i%2==0{a.push(bench(before::score,&dirs,&ts,14));b.push(bench(after::score,&dirs,&ts,14));}else{b.push(bench(after::score,&dirs,&ts,14));a.push(bench(before::score,&dirs,&ts,14));}}
 a.sort();b.sort();println!("{shape} {query:?} ns/score: {} -> {}",a[3],b[3]);}
}
"""
with tempfile.TemporaryDirectory() as tmp:
 d=P(tmp)
 for tag in ['before','after']:
    b=d/tag;b.mkdir();raw=b/p;raw.parent.mkdir(parents=True);raw.write_text(src(p));
    if tag=='after':subprocess.run(['git','apply',patch],cwd=b,check=True)
    w=b/'workspace';w.mkdir();(w/'git').mkdir()
    (w/'search.rs').write_text(raw.read_text()+'''
pub(crate) fn probe(terms:&[String],path:&str,buf:&mut String)->Option<i64>{
 let i=path.rfind('/').map_or(0,|x|x+1);score(terms,path,i,path.matches('/').count() as i64,buf)}
pub(crate) fn rank_probe(files:&[String],terms:&[String])->(usize,bool){let (rows,cut)=rank(Path::new("."),terms,files.iter().map(String::as_str),false);(rows.len(),cut)}
pub(crate) fn terms_probe(s:&str)->Vec<String>{terms(s)}
''')
    (b/'query.rs').write_text(src(h/'query.rs')); ws=src(h/'workspace.rs')
    (b/'workspace.rs').write_text('use serde::{Serialize,Serializer,ser::SerializeStruct};mod git;pub(super) mod search;\n'+section(ws,'const MAX_ENTRIES:','#[derive(Serialize)]\npub(super) struct WorkspaceListing'))
    git=src(h/'workspace/git.rs')
    (w/'git.rs').write_text('use anyhow::{Result,ensure};use std::path::Path;mod command;use command::{os,read,run};\n'+section(git,'fn repository(','fn require_repository(')+section(git,'pub(super) fn visible_files(','// Deleted files'))
    (w/'git/command.rs').write_text(src(h/'workspace/git/command.rs'))
    (b/'mod.rs').write_text('''mod query;mod workspace;pub(super) use workspace::search::{probe as score,terms_probe as terms,rank_probe as rank};
pub(super) fn search(root:&std::path::Path,q:String)->anyhow::Result<Vec<u8>>{Ok(serde_json::to_vec(&workspace::search::search(root,q)?)?)}''')
 (d/'main.rs').write_text(rs);args=[rustc,'--edition=2024','-O','-Awarnings','-L','dependency='+str(P(libs['serde']).parent)]
 for name in ['anyhow','serde','serde_json','tempfile','proteus_contracts']:args+=['--extern',name+'='+libs[name]]
 for nm in ['plain','git']:
    root=d/nm;root.mkdir();(root/'nested').mkdir();(root/'report-dir').mkdir()
    for i in range(256):(root/('nested' if i%2 else 'report-dir')/f'file-{i:03} REPORT-Кİ-🦀.txt').touch()
    if nm=='git':
        subprocess.run(['git','init','-q'],cwd=root,check=True)
        (root/'.gitignore').write_text('ignored-report\n');(root/'ignored-report').touch()
        (root/'report-missing').touch();subprocess.run(['git','add','.'],cwd=root,check=True);(root/'report-missing').unlink()
 for mode in ['test','run']:
    subprocess.run(args+(['--test'] if mode=='test' else [])+['main.rs','-o',mode],cwd=d,check=True)
    subprocess.run([str(d/mode)]+(['--test-threads=1'] if mode=='test' else [str(d)]),cwd=d,check=True)
