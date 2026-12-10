#![allow(dead_code)]
#[path="A/src/settings/mod.rs"] mod a;
#[path="B/src/settings/mod.rs"] mod b;
use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell, collections::BTreeSet};
use a::reconcile as old;
use b::reconcile as new;
use proteus_contracts::app_protocol::addons::AppAddonsUpdate;
use serde_json::{Value, json};
struct Meter;
thread_local! {static COUNT:Cell<Option<usize>>=const{Cell::new(None)};}
#[global_allocator] static ALLOC:Meter=Meter;
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self,l:Layout)->*mut u8{mark();unsafe{System.alloc(l)}}
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{mark();unsafe{System.realloc(p,l,n)}}
    unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn mark(){let _=COUNT.try_with(|c|if let Some(n)=c.get(){c.set(Some(n+1));});}
fn measure<R>(f:impl FnOnce()->R)->(R,usize){
    COUNT.with(|c|c.set(Some(0)));let out=f();(out,COUNT.with(|c|c.replace(None).unwrap()))
}
fn update(plugins:Vec<Value>, servers:Vec<Value>, disabled:Vec<String>)->AppAddonsUpdate{
    serde_json::from_value(json!({
        "addons":{"plugins":plugins,"disabled_mcp_servers":disabled,"disabled_skills":[]},
        "mcp_servers":servers
    })).unwrap()
}
fn plugin(path:&str,enabled:bool)->Value{json!({"path":path,"enabled":enabled})}
fn server(name:&str,variant:usize)->Value{json!({"name":name,"command":format!("driver-{variant}")})}
fn seeded(mut seed:u64)->AppAddonsUpdate {
    fn next(seed:&mut u64)->usize{
        *seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1); (*seed>>31) as usize
    }
    let mut plugins=Vec::new();let mut servers=Vec::new();let mut disabled=Vec::new();
    let names=["alpha","бета","charlie","δ","é"];
    for _ in 0..(next(&mut seed)%9){
        let x=next(&mut seed);
        plugins.push(plugin(names[x%names.len()],x%2==0));
    }
    for _ in 0..(next(&mut seed)%9){
        let x=next(&mut seed);
        servers.push(server(names[x%names.len()],x%3));
        if x%5==0{disabled.push(names[x%names.len()].into());}
    }
    update(plugins,servers,disabled)
}
#[test]
fn catalog_rebases_preserve_warnings_and_local_state_with_repeated_keys() {
    let mut checks=0;
    for seed in 0..2500 {
        let before=seeded(seed);
        let accepted=seeded(seed+18792);
        let incoming=seeded(seed*11+29);
        for intent in [0,1,2]{
            let (x,y)=match intent {
                1=>(Some(old::Replacement::Plugin{old:"alpha".into(),new:"бета".into()}),
                    Some(new::Replacement::Plugin{old:"alpha".into(),new:"бета".into()})),
                2=>(Some(old::Replacement::Mcp{old:"alpha".into(),new:"бета".into()}),
                    Some(new::Replacement::Mcp{old:"alpha".into(),new:"бета".into()})),
                _=>(None,None),
            };
            let ca=old::CatalogChange{before:before.clone(),replacement:x};
            let cb=new::CatalogChange{before:before.clone(),replacement:y};
            let (mut a,mut b)=(incoming.clone(),incoming.clone());
            let protected=BTreeSet::from(["δ".to_owned()]);
            assert_eq!(ca.rebase(&mut a,&accepted,&protected),cb.rebase(&mut b,&accepted,&protected));
            assert_eq!(a,b);
            assert_eq!(ca.rebase(&mut a,&accepted,&protected),cb.rebase(&mut b,&accepted,&protected));
            assert_eq!(a,b);
            checks+=2;
        }
    }
    eprintln!("catalog_rebase_parity={checks}");
}
#[test]
fn unchanged_catalogue_avoids_cloning_every_candidate_key() {
    let plugins=(0..512).map(|i|plugin(&format!("plugins/plugin-{i:04}"),true)).collect();
    let servers=(0..512).map(|i|server(&format!("server-{i:04}"),i)).collect();
    let before=update(plugins,servers,Vec::new());
    let (mut a,mut b)=(before.clone(),before.clone());
    let ca=old::CatalogChange{before:before.clone(),replacement:None};
    let cb=new::CatalogChange{before:before.clone(),replacement:None};
    let protected=BTreeSet::new();
    let (wa,pa)=measure(||ca.rebase(&mut a,&before,&protected));
    let (wb,pb)=measure(||cb.rebase(&mut b,&before,&protected));
    assert_eq!(wa,wb);assert!(wa.is_empty());assert_eq!(a,b);assert!(pa>100*pb);
    eprintln!("unchanged_512_plugin_and_512_mcp_allocation_calls={pa}->{pb}");
}
