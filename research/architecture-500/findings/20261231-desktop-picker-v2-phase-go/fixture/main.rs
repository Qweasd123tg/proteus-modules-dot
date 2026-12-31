// Exact upstream Picker/ModelOption/Offer and validator snippets extracted from
// recorded blobs. This is sort-phase timing, not provider fetch/render/IPC.
#![allow(dead_code)]
use std::{hint::black_box,time::Instant};

#[cfg(count_alloc)]
mod allocation {
    use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicU64,Ordering::Relaxed}};
    pub struct Counter;
    static CALLS:AtomicU64=AtomicU64::new(0);
    static ALLOC:AtomicU64=AtomicU64::new(0);
    static FREE:AtomicU64=AtomicU64::new(0);
    static LIVE:AtomicU64=AtomicU64::new(0);
    static PEAK:AtomicU64=AtomicU64::new(0);
    fn grow(bytes:u64) {
        let live=LIVE.fetch_add(bytes,Relaxed)+bytes;
        PEAK.fetch_max(live,Relaxed);
    }
    fn shrink(bytes:u64) { LIVE.fetch_sub(bytes,Relaxed); }
    // Measurement-only forwarding allocator, never in the product patch.
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self,l:Layout)->*mut u8 {
            let p=unsafe {System.alloc(l)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(l.size() as u64,Relaxed);grow(l.size() as u64);}
            p
        }
        unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8 {
            let p=unsafe {System.alloc_zeroed(l)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(l.size() as u64,Relaxed);grow(l.size() as u64);}
            p
        }
        unsafe fn dealloc(&self,p:*mut u8,l:Layout) {
            FREE.fetch_add(l.size() as u64,Relaxed);shrink(l.size() as u64);unsafe {System.dealloc(p,l)}
        }
        unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {
            let p=unsafe {System.realloc(p,l,n)};
            if !p.is_null(){
                CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(n as u64,Relaxed);FREE.fetch_add(l.size() as u64,Relaxed);
                // Requested live bytes after successful realloc. System's
                // internal relocation scratch is not observed or claimed.
                if n>=l.size(){grow((n-l.size()) as u64);}else{shrink((l.size()-n) as u64);}
            }
            p
        }
    }
    #[global_allocator] static GLOBAL:Counter=Counter;
    pub fn begin()->[u64;4]{
        let live=LIVE.load(Relaxed);
        PEAK.store(live,Relaxed);
        [CALLS.load(Relaxed),ALLOC.load(Relaxed),FREE.load(Relaxed),live]
    }
    pub fn finish(before:[u64;4])->[u64;6]{
        [CALLS.load(Relaxed)-before[0],ALLOC.load(Relaxed)-before[1],FREE.load(Relaxed)-before[2],
         before[3],LIVE.load(Relaxed),PEAK.load(Relaxed).saturating_sub(before[3])]
    }
}
#[cfg(not(count_alloc))]
mod allocation {
    pub fn begin()->[u64;4]{[0;4]}
    pub fn finish(_: [u64;4])->[u64;6]{[0;6]}
}

mod ui {
    use super::{allocation,black_box,Instant};
    use anyhow::Result;
    use serde::{Deserialize,Serialize};
    use serde_json::{Map,Value,json};
    use std::hash::{Hash,Hasher,DefaultHasher};
    mod old {include!("before.rs");}
    mod new {include!("after.rs");}
    include!("contract.rs");
    include!("offer.rs");
    include!("validate.rs");

    #[derive(Clone,Copy)]
    enum Order { Absent, Aligned, Full, Superset, Sparse, MissingOne, StaleHead, StaleMiddle, StaleTail, StaleMany, Duplicated }
    #[derive(Clone,Copy)]
    struct Case { name:&'static str, n:usize, order:Order, duplicate_rows:bool, near_cap:bool }
    const CASES:&[Case]=&[
        Case{name:"small4-absent",n:4,order:Order::Absent,duplicate_rows:false,near_cap:false},
        Case{name:"small4-full",n:4,order:Order::Full,duplicate_rows:false,near_cap:false},
        Case{name:"small12-partial",n:12,order:Order::Sparse,duplicate_rows:false,near_cap:false},
        Case{name:"127-full",n:127,order:Order::Full,duplicate_rows:false,near_cap:false},
        Case{name:"128-full",n:128,order:Order::Full,duplicate_rows:false,near_cap:false},
        Case{name:"128-stale-head",n:128,order:Order::StaleHead,duplicate_rows:false,near_cap:false},
        Case{name:"128-stale-tail",n:128,order:Order::StaleTail,duplicate_rows:false,near_cap:false},
        Case{name:"129-full",n:129,order:Order::Full,duplicate_rows:false,near_cap:false},
        Case{name:"1024-full",n:1024,order:Order::Full,duplicate_rows:false,near_cap:false},
        Case{name:"1024-aligned",n:1024,order:Order::Aligned,duplicate_rows:false,near_cap:false},
        Case{name:"1024-superset",n:1024,order:Order::Superset,duplicate_rows:false,near_cap:false},
        Case{name:"1024-absent",n:1024,order:Order::Absent,duplicate_rows:false,near_cap:false},
        Case{name:"1024-sparse",n:1024,order:Order::Sparse,duplicate_rows:false,near_cap:false},
        Case{name:"1024-missing-one",n:1024,order:Order::MissingOne,duplicate_rows:false,near_cap:false},
        Case{name:"1024-stale-head",n:1024,order:Order::StaleHead,duplicate_rows:false,near_cap:false},
        Case{name:"1024-stale-middle",n:1024,order:Order::StaleMiddle,duplicate_rows:false,near_cap:false},
        Case{name:"1024-stale-tail",n:1024,order:Order::StaleTail,duplicate_rows:false,near_cap:false},
        Case{name:"1024-stale-many",n:1024,order:Order::StaleMany,duplicate_rows:false,near_cap:false},
        Case{name:"1024-duplicates",n:1024,order:Order::Duplicated,duplicate_rows:true,near_cap:false},
        Case{name:"1024-near-cap",n:1024,order:Order::Full,duplicate_rows:false,near_cap:true},
        Case{name:"1024-near-cap-stale-head",n:1024,order:Order::StaleHead,duplicate_rows:false,near_cap:true},
        Case{name:"1024-near-cap-stale-tail",n:1024,order:Order::StaleTail,duplicate_rows:false,near_cap:true},
        Case{name:"1024-near-cap-missing-one",n:1024,order:Order::MissingOne,duplicate_rows:false,near_cap:true},
        Case{name:"1024-near-cap-stale-many",n:1024,order:Order::StaleMany,duplicate_rows:false,near_cap:true},
    ];

    struct Data { routes:Vec<ModelOption>, prefs:Value, package_bytes:usize }
    fn data(c:Case)->Data {
        let special=[
            "β-v01-rc","plain","β-v1","β-v.2","β-v2..0","alpha-8","β-v3","alpha-12","β-v3.0",
            "β-v99999999999999999999999999999999999999999999999999999999",
        ];
        let mut names:Vec<String>=(0..c.n).map(|i|{
            let mut s=special.get(i).map(|s|(*s).to_owned()).unwrap_or_else(||{
                let family=["nova","β","gpt","alpha"][i%4];
                format!("{family}-{:02}.{}-{i:04}",i/16,i%16)
            });
            if c.near_cap { s.push('-');s.push_str(&"x".repeat(42)); }
            s
        }).collect();
        if c.duplicate_rows { names[1]=names[0].clone(); }
        let mut order:Vec<_>=match c.order {
            Order::Absent=>vec![],
            Order::Aligned=>names.clone(),
            Order::Sparse=>names.iter().step_by(3).cloned().collect(),
            _=>names.iter().rev().cloned().collect(),
        };
        match c.order {
            Order::Superset=>{order.push("retired".into());order.push(names[0].clone());}
            Order::MissingOne=>{order.pop();}
            Order::StaleHead=>{order[c.n-1]="retired".into();}
            Order::StaleMiddle=>{order[c.n/2]="retired".into();}
            Order::StaleTail=>{order[0]="retired".into();}
            Order::StaleMany=>{
                // Three unknown IDs, retained order cardinality, two equal
                // Unicode/numeric version keys in the same first-seen family.
                for i in [0,2,5] {order[c.n-1-i]=format!("retired-{i}");}
            }
            Order::Duplicated=>{order.push(names[0].clone());order.push("retired".into());}
            _=>(),
        }
        let prefs=json!({"label":"test","order":order,"hidden":[names[0].clone()],
                         "hidden_efforts":{(names[0].clone()):["low"]}});
        let package=json!({"picker":{"provider":prefs.clone()}});
        let map=package.as_object().unwrap();
        validate_package_preferences(map).unwrap();
        let package_bytes=serde_json::to_vec(map).unwrap().len();
        assert!(package_bytes<=64*1024);
        if c.near_cap{assert!(package_bytes>55*1024);}
        let routes=names.into_iter().enumerate().map(|(i,name)|ModelOption{
            provider:"provider".into(),name,label:format!("Label {i}"),
            description:Some(format!("Description {i}")),hidden:false,
            reasoning_efforts:if i%2==0{vec!["low".into(),"medium".into()]}else{vec!["high".into()]},
            default_reasoning_effort:None,
        }).collect();
        Data{routes,prefs,package_bytes}
    }
    impl Data {
        fn desktop(&self)->Vec<(&str,Vec<&str>)>{
            self.routes.iter().map(|r|(r.name.as_str(),r.reasoning_efforts.iter().map(String::as_str).collect())).collect()
        }
        fn offers(&self)->Vec<Offer<'_>>{
            self.routes.iter().map(|r|Offer{name:&r.name,route:Some(r),label:&r.label,description:&r.description}).collect()
        }
        fn pickers(&self)->(old::Picker,new::Picker){
            let a:old::Picker=serde_json::from_value(self.prefs.clone()).unwrap();
            let b:new::Picker=serde_json::from_value(self.prefs.clone()).unwrap();
            assert_eq!(serde_json::to_value(&a).unwrap(),serde_json::to_value(&b).unwrap());
            (a,b)
        }
    }
    fn equal_offers(a:&[Offer<'_>],b:&[Offer<'_>]){
        assert_eq!(a.len(),b.len());
        for (a,b) in a.iter().zip(b){
            assert_eq!(a.name,b.name);
            assert_eq!(a.label,b.label);
            assert_eq!(a.description,b.description);
            assert_eq!(a.route,b.route);
            assert!(std::ptr::eq(a.route.unwrap(),b.route.unwrap()));
        }
    }
    fn desktop_hash(rows:&[(&str,Vec<&str>)],prefs:&Value)->u64{
        let mut h=DefaultHasher::new();
        rows.hash(&mut h);serde_json::to_vec(prefs).unwrap().hash(&mut h);h.finish()
    }
    fn offers_hash(rows:&[Offer<'_>],prefs:&Value)->u64{
        let mut h=DefaultHasher::new();
        for r in rows {
            (r.name,r.label,r.description,r.route.unwrap().reasoning_efforts.as_slice()).hash(&mut h);
        }
        serde_json::to_vec(prefs).unwrap().hash(&mut h);h.finish()
    }
    fn parity_one(c:Case){
        let d=data(c);
        let (a,b)=d.pickers();
        let mut aa=d.desktop();let mut bb=d.desktop();
        old::desktop(&a,&mut aa);new::desktop(&b,&mut bb);assert_eq!(aa,bb);
        let mut ao=d.offers();let mut bo=d.offers();
        a.sort_by(&mut ao,|m|m.name);b.sort_by(&mut bo,|m|m.name);equal_offers(&ao,&bo);
        if matches!(c.order,Order::StaleMany) {
            // MAX ties must inherit the original stable version-family order,
            // with β-v01-rc and β-v1 numerically equal and incoming stable.
            let expected=[0,2,5].map(|i|d.routes[i].name.as_str());
            assert_eq!(aa[aa.len()-3..].iter().map(|row|row.0).collect::<Vec<_>>(),expected);
            assert_eq!(bb[bb.len()-3..].iter().map(|row|row.0).collect::<Vec<_>>(),expected);
            assert_eq!(ao[ao.len()-3..].iter().map(|row|row.name).collect::<Vec<_>>(),expected);
            assert_eq!(bo[bo.len()-3..].iter().map(|row|row.name).collect::<Vec<_>>(),expected);
        }
        let av=serde_json::to_value(&a).unwrap();let bv=serde_json::to_value(&b).unwrap();
        assert_eq!(av,bv);
        // User-hidden names and effort rows remain attached to the same names.
        let left:Vec<_>=ao.iter().filter(|r|!a.hidden.contains(r.name)).map(|r|r.name).collect();
        let right:Vec<_>=bo.iter().filter(|r|!b.hidden.contains(r.name)).map(|r|r.name).collect();
        assert_eq!(left,right);
        println!("parity,{},{},{},{:016x},{:016x}",c.name,c.n,d.package_bytes,desktop_hash(&aa,&av),offers_hash(&ao,&av));
    }
    fn cpu_ns()->u128{
        let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
        t.tv_sec as u128*1_000_000_000+t.tv_nsec as u128
    }
    fn batch_size(n:usize)->usize {
        if n<=12{4096}else if n<=129{256}else{64}
    }
    fn bench(c:Case,variant:&str,shape:&str){
        assert!(variant=="old"||variant=="new");
        let d=data(c);let (a,b)=d.pickers();let reps=batch_size(c.n);
        let prefs=serde_json::to_value(&a).unwrap();
        let (wall,cpu,counts,hash)=match shape {
            "desktop"=>{
                let mut expected=d.desktop();old::desktop(&a,&mut expected);
                let mut inputs:Vec<_>=(0..reps).map(|_|d.desktop()).collect();
                let before=allocation::begin();let start=Instant::now();let c0=cpu_ns();
                if variant=="old"{for rows in &mut inputs{old::desktop(&a,black_box(rows));}}
                else{for rows in &mut inputs{new::desktop(&b,black_box(rows));}}
                let cpu=cpu_ns()-c0;let wall=start.elapsed().as_nanos();let counts=allocation::finish(before);
                for rows in &inputs{assert_eq!(rows,&expected);}
                (wall,cpu,counts,desktop_hash(&inputs[0],&prefs))
            },
            "offer"=>{
                let mut expected=d.offers();a.sort_by(&mut expected,|m|m.name);
                let mut inputs:Vec<_>=(0..reps).map(|_|d.offers()).collect();
                let before=allocation::begin();let start=Instant::now();let c0=cpu_ns();
                if variant=="old"{for rows in &mut inputs{a.sort_by(black_box(rows),|m|m.name);}}
                else{for rows in &mut inputs{b.sort_by(black_box(rows),|m|m.name);}}
                let cpu=cpu_ns()-c0;let wall=start.elapsed().as_nanos();let counts=allocation::finish(before);
                for rows in &inputs{equal_offers(rows,&expected);}
                (wall,cpu,counts,offers_hash(&inputs[0],&prefs))
            },
            _=>panic!("bad shape")
        };
        println!("{variant},{shape},{},{},{},{reps},{wall},{cpu},{},{},{},{},{},{},{hash:016x}",
                 c.name,c.n,d.package_bytes,counts[0],counts[1],counts[2],counts[3],counts[4],counts[5]);
    }
    pub fn run(){
        let args:Vec<_>=std::env::args().collect();
        match args[1].as_str(){
            "parity"=>{for c in CASES{parity_one(*c);}}
            "cases"=>{for c in CASES{println!("{}",c.name);}}
            "bench"=>{let c=CASES.iter().find(|c|c.name==args[3]).unwrap();bench(*c,&args[2],&args[4]);}
            _=>panic!("bad mode"),
        }
    }
}
fn main(){ui::run()}
