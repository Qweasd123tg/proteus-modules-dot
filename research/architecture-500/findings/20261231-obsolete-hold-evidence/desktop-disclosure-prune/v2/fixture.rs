//! Source-linked old/new record_toggle, prune, settle, Toggle progress, owner scan,
//! exact Tween and easing, actual SharedString/EntityId and actual DiffView range batching.
//! Fixed injected clocks + window-global adapter; no native draw/event-loop/FPS claim.
#![allow(dead_code)]
use std::{collections::{HashMap,hash_map::RandomState},time::{Duration,Instant},hint::black_box};
use gpui_shared_string::SharedString;
#[path="../shared/motion.rs"] mod motion;
use motion::{SLOW,Tween};
#[path="../shared/entity.rs"] mod entity; use entity::EntityId;
#[path="../shared/easing.rs"] mod easing; use easing::ease_in_out_cubic;
#[path="../shared/ranges.rs"] mod ranges; use ranges::disclosure_ranges;
#[path="../shared/old_phase.rs"] mod old;
#[path="new_phase.rs"] mod new;
#[cfg(count_prunes)] thread_local!{static SCANS:std::cell::Cell<u64>=const{std::cell::Cell::new(0)};static VISITS:std::cell::Cell<u64>=const{std::cell::Cell::new(0)};}
#[inline(always)] fn note_scan(){#[cfg(count_prunes)] SCANS.set(SCANS.get()+1);}
#[inline(always)] fn note_visit(){#[cfg(count_prunes)] VISITS.set(VISITS.get()+1);}
#[cfg(count_prunes)] fn counts()->(u64,u64){(SCANS.replace(0),VISITS.replace(0))}
fn id(n:u64)->EntityId{EntityId::from((1u64<<32)|n)}
#[derive(Clone)]struct Event {key:SharedString,now:Instant,at:Instant,open:bool,owner:Option<EntityId>,full:bool,reduce:bool,settle:bool}
#[derive(Debug,PartialEq)]struct Row {key:SharedString,from:u32,open:bool,owner:Option<EntityId>,age:Duration,sample:Option<u32>,end:Option<u32>}
#[derive(Debug,Default,PartialEq)]struct Snapshot {capacity:usize,rows:Vec<Row>,animate:Option<bool>,running:[bool;4]}
fn event(key:SharedString,now:Instant,open:bool)->Event {Event{key,now,at:now+Duration::from_nanos(1),open,owner:Some(id(1)),full:true,reduce:false,settle:false}}
fn parity(){
    let start=Instant::now();let query=start+Duration::from_secs(100);let mut checks=0;
    for seed in 0u64..128 {
        let hasher=RandomState::new();let mut a=old::App::new(start,hasher.clone());let mut b=new::App::new(start,hasher);
        let mut r=seed+11;
        for i in 0..400 {
            r=r.wrapping_mul(6364136223846793005).wrapping_add(1);
            // Inject backwards time, exact expiry and new starts separately; keys collide and change owners.
            let now=start+if i%11==0 {SLOW-Duration::from_nanos(1)}else if i%17==0 {SLOW}else{Duration::from_micros((r>>18)%800_000)};
            let mut e=event(format!("diff-{}-file.rs",(r>>32)%70).into(),now,r&1==0);
            e.owner=[None,Some(id(1)),Some(id(2))][((r>>5)%3) as usize]; e.full=(r>>8)%29!=0; e.reduce=(r>>16)%31==0;e.settle=i%13==0;
            if i%19==0 {e.at=now-Duration::from_nanos(1);} // source saturating clock semantics
            assert_eq!(a.record(&e),b.record(&e));assert_eq!(a.snap(now,query),b.snap(now,query),"seed={seed}, i={i}");checks+=1;
        }
    }
    // Real fold-all cardinality and reference ranges: all 1000 changed unique paths, then exactly the reverse.
    for n in [1usize,15,16,17,40,1000] {
        let hasher=RandomState::new();let mut a=old::App::new(start,hasher.clone());let mut b=new::App::new(start,hasher);
        for open in [false,true] {
            let mut ar=Vec::new();let mut br=Vec::new();
            let mut events=Vec::new();
            for i in 0..n {let now=start+Duration::from_micros((i+if open{2000}else{0}) as u64);events.push(event(format!("diff-7-file-{i:04}.rs").into(),now,open));}
            assert!(disclosure_ranges(n,|i|{assert!(a.record(&events[i]));true},|range|ar.push(range)));
            assert!(disclosure_ranges(n,|i|{assert!(b.record(&events[i]));true},|range|br.push(range)));
            assert_eq!(ar,br);assert_eq!(a.snap(events[n-1].now,query),b.snap(events[n-1].now,query)); checks+=1;
        }
        // Record at exact expiry and then a motion clear; same capacity and surviving map.
        let mut e=event("end".into(),start+SLOW+Duration::from_millis(4),true);assert_eq!(a.record(&e),b.record(&e));assert_eq!(a.snap(e.now,query),b.snap(e.now,query));checks+=1;
        e.reduce=true;e.settle=true;assert_eq!(a.record(&e),b.record(&e));assert_eq!(a.snap(e.now,query),b.snap(e.now,query));checks+=1;
    }
    println!("PARITY,{checks},exact map keys/len/capacity/from/open/owner/start/reveal/running/motion/ranges");
}
fn make_events(label:&str,n:usize,start:Instant)->Vec<Event>{
    let mut events=Vec::new();
    match label {
       "one-empty"=> events.push(event("one".into(),start,true)),
       "one-active"=>{events.push(event("one".into(),start,true));events.push(event("one".into(),start+SLOW/2,false));},
       "one-expired"=>{events.push(event("one".into(),start,true));events.push(event("one".into(),start+SLOW+Duration::from_nanos(1),false));},
       "one-reduced"=>{let mut e=event("one".into(),start,true);e.reduce=true;e.settle=true;events.push(e);},
       _=>{
          for i in 0..n {events.push(event(format!("diff-7-file-{i:04}.rs").into(),start+Duration::from_micros(i as u64),false));}
          if label.ends_with("-reverse") {for i in 0..n {events.push(event(format!("diff-7-file-{i:04}.rs").into(),start+Duration::from_millis(100)+Duration::from_micros(i as u64),true));}}
          if label.ends_with("-cross") {for i in 0..n {events.push(event(format!("diff-7-more-{i:04}.rs").into(),start+SLOW+Duration::from_micros(i as u64),true));}}
       }
    }
    events
}
fn sched()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn main(){
    parity();
    let args:Vec<_>=std::env::args().collect();let wanted=args.get(1).map(String::as_str).unwrap_or("all");if wanted=="parity"{return;}
    let start=Instant::now();let cases=[("one-empty",1,200_000), ("one-active",1,120_000),("one-expired",1,120_000),("one-reduced",1,200_000),
        ("fresh-fifteen",15,18_000),("fresh-sixteen",16,18_000),("fresh-seventeen",17,18_000),("fresh-forty",40,8_000),("forty-reverse",40,3_000),("forty-cross",40,3_000),("fresh-thousand",1000,24),("thousand-reverse",1000,12),("thousand-cross",1000,12)];
    for (label,n,iters) in cases {
        if wanted!="all" && wanted!=label{continue;}
        let events=make_events(label,n,start);let hasher=RandomState::new();
        let oa=|iters:usize|{let mut digest=0u64;for _ in 0..iters{
            let mut a=old::App::new(start,hasher.clone());
            disclosure_ranges(events.len(),|i|a.record(black_box(&events[i])),|range|{black_box(range);});
            let (len,cap,animate)=black_box(a.digest());digest=digest.wrapping_add((len+cap+usize::from(animate))as u64);
        }black_box(digest)};
        let nb=|iters:usize|{let mut digest=0u64;for _ in 0..iters{
            let mut b=new::App::new(start,hasher.clone());
            disclosure_ranges(events.len(),|i|b.record(black_box(&events[i])),|range|{black_box(range);});
            let (len,cap,animate)=black_box(b.digest());digest=digest.wrapping_add((len+cap+usize::from(animate))as u64);
        }black_box(digest)};
        assert_eq!(oa(1),nb(1));
        #[cfg(count_prunes)] {
            counts();let a=oa(1);let ac=counts();let b=nb(1);let bc=counts();assert_eq!(a,b);
            println!("COUNTS,{label},{n},{},{},{},{},{},{}",events.len(),ac.0,bc.0,ac.1,bc.1,a);
        }
        #[cfg(not(count_prunes))] {
            let timed=|f:&dyn Fn(usize)->u64|{let cpu=sched();let wall=Instant::now();let d=f(iters);let w=wall.elapsed().as_nanos();(sched()-cpu,w,d)};
            for pair in 0..9{let (a,b,a2)=if pair%2==0{(timed(&oa),timed(&nb),timed(&oa))}else{let b=timed(&nb);(timed(&oa),b,timed(&oa))};
              assert_eq!(a.2,b.2);assert_eq!(a2.2,b.2);
              println!("TIME,{label},{n},{},{iters},{pair},{},{},{},{},{},{},{}",events.len(),a.0,b.0,a2.0,a.1,b.1,a2.1,a.2);
            }
        }
    }
}
