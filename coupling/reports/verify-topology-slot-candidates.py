#!/usr/bin/env python3
"""Exact native topology renderers, real compiled contract types. No service or filesystem agent actions."""
import io, json, os, pathlib, shutil, subprocess, sys, tarfile, tempfile
repo, patch, artifacts, rustc=map(os.path.abspath,sys.argv[1:]); P=pathlib.Path
pin='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
r=P('crates/proteus-core/src/core/topology_render')
lib=next(p for a in map(json.loads,open(artifacts)) if a.get('reason')=='compiler-artifact' and a['target']['name']=='proteus_contracts' for p in a['filenames'] if p.endswith('.rlib'))
rs=r"""
#![allow(unused_imports,dead_code)]
mod core {pub use proteus_contracts::app_protocol::topology::*;}
mod before{pub mod topology_render;}
mod after{pub mod topology_render;}
use core::*;use std::{hint::black_box,time::Instant};
fn fixture(slots:usize,per:usize,variant:usize,active:usize)->TopologySnapshot{
 let mut s=TopologySnapshot::default();
 for i in 0..slots{
    let id=format!("slot-{i:04}");let selected=match variant%4{0|1=>"chosen",2=>"missing",_=>"-"};
    s.slots.push(SlotTopology{id:id.clone(),order:((slots-i)%7) as u32,active_module:(active>0 && i%active==0).then(||selected.into()),..Default::default()});
    for j in 0..per{
      let key=if j+1==per||j+2==per {"chosen".to_owned()} else if j==0 { "-".into() } else {format!("модуль{j}")};
      let source=match j%3{0=>ModuleSourceTopology::Process,1=>ModuleSourceTopology::Builtin,_=>ModuleSourceTopology::Config};
      s.modules.push(ModuleTopology{slot:id.clone(),id:key,source,..Default::default()});
    }
 }
 if !s.modules.is_empty(){let k=(s.modules.len()/2).max(1)%s.modules.len();match variant/4{1=>s.modules.rotate_left(k),2=>s.modules.reverse(),3=>{for i in (1..s.modules.len()).rev(){s.modules.swap(i,(i*179+13)%(i+1));}},_=>{}}}
 s
}
#[test] fn compare_views(){parity();}
fn parity(){
 let mut cases=0;
 for n in [0,1,2,3,7,11]{for m in [0,1,2,4]{for variant in 0..16{for active in [0,1,2,5]{
 let mut s=fixture(n,m,variant,active);
 // External snapshots may duplicate slots and include unrelated or unknown edges.
 if variant%2==1 && !s.slots.is_empty(){s.slots.push(s.slots[0].clone());}
 if variant%3==1{s.edges.push(TopologyEdge{from:"slot:slot-0000".into(),to:"tools".into(),..Default::default()});}
 assert_eq!(before::topology_render::render_topology_table(&s),after::topology_render::render_topology_table(&s));
 assert_eq!(before::topology_render::render_topology_markdown(&s),after::topology_render::render_topology_markdown(&s));
 assert_eq!(before::topology_render::render_topology_map(&s),after::topology_render::render_topology_map(&s));
 cases+=1;
 }}}}println!("snapshots={cases} exact full table/map/markdown strings={}",cases*3);
}
type F=fn(&TopologySnapshot)->String;
fn bench(f:F,s:&TopologySnapshot,count:usize)->u128{let start=Instant::now();let mut sum=0;for _ in 0..count{sum+=black_box(f(black_box(s))).len()}black_box(sum);start.elapsed().as_nanos()/count as u128}
fn time(name:&str,a:F,b:F,s:&TopologySnapshot,n:usize){
 assert_eq!(a(s),b(s));let mut v=vec![];let mut w=vec![];for i in 0..9{
 if i%2==0{v.push(bench(a,s,n));w.push(bench(b,s,n));}else{w.push(bench(b,s,n));v.push(bench(a,s,n));}}
 v.sort();w.sort();println!("{name} slots={} modules={} stock_ns={} patched_ns={}",s.slots.len(),s.modules.len(),v[4],w[4]);
}
fn main(){parity();for (n,per,v,active,k) in [(1,8,1,1,200),(8,3,1,1,200),(16,8,1,1,100),(64,8,1,1,30),(256,8,1,1,3),(256,8,1,0,15),(256,8,1,256,15),(64,8,9,1,20)]{
 let s=fixture(n,per,v,active);let label=format!("table variant={v} cadence={active}");time(&label,before::topology_render::render_topology_table,after::topology_render::render_topology_table,&s,k);
 if n==64 && v==1 {time("markdown",before::topology_render::render_topology_markdown,after::topology_render::render_topology_markdown,&s,5);}
}}
"""
with tempfile.TemporaryDirectory() as td:
 d=P(td)
 for ver in ['before','after']:
    b=d/(ver+'src');b.mkdir();archive=subprocess.check_output(['git','-C',repo,'archive',pin,str(r),str(r)+'.rs'])
    with tarfile.open(fileobj=io.BytesIO(archive)) as t:t.extractall(b,filter='data')
    if ver=='after':subprocess.run(['git','apply',patch],cwd=b,check=True)
    (d/ver).mkdir();shutil.copytree(b/r,d/ver/'topology_render');shutil.copyfile(b/(str(r)+'.rs'),d/ver/'topology_render.rs')
 (d/'main.rs').write_text(rs)
 args=[rustc,'--edition=2024','-O','-L','dependency='+str(P(lib).parent),'--extern','proteus_contracts='+lib]
 for mode in ['test','run']:
    subprocess.run(args+(['--test'] if mode=='test' else [])+['main.rs','-o',mode],cwd=d,check=True)
    subprocess.run([str(d/mode)]+(['--test-threads=1'] if mode=='test' else []),cwd=d,check=True)
