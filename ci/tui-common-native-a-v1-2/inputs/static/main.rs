// New recovery phase driver. Exact extracted production rank/ownership,
// synthetic typed inputs, no native layout or whole-app claim.
#![allow(dead_code)]
use std::{cell::{Cell,RefCell},rc::Rc,hash::{Hash,Hasher,DefaultHasher},hint::black_box,time::Instant};
mod fuzzy;
mod old;
mod new;

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
struct SelectOption<T> {
    title: String, value: T, category: Option<String>, search_text: Option<String>, disabled: bool,
}
struct SelectProps<T> {
    skip_filter: bool, render_filter: bool, filter_threshold: f64,
    search: Option<Rc<dyn Fn(&str)->Vec<SelectOption<T>>>>,
    options: Rc<dyn Fn(&str)->Vec<SelectOption<T>>>,
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Route { Static, Owned, DynamicFresh, DynamicShared }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Mode { Cold, Warm, Life, OpenClose, BatchWarm }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Style { Unique, Mixed, Duplicate, Disabled90, DisabledAll }
struct Case {
    name: &'static str, n: usize, bytes: usize, reps: usize, route: Route, mode: Mode,
    style: Style, q1: &'static str, q2: &'static str, threshold: f64,
}
macro_rules! c {
    ($name:literal,$n:literal,$bytes:literal,$reps:literal,$route:ident,$mode:ident,$style:ident,$q1:literal,$q2:literal) => {
        Case{name:$name,n:$n,bytes:$bytes,reps:$reps,route:Route::$route,mode:Mode::$mode,
            style:Style::$style,q1:$q1,q2:$q2,threshold:0.0}
    }
}
const CASES: &[Case] = &[
    c!("static_cold_empty",0,32,2000,Static,Cold,Unique,"hello","hell"),
    c!("static_cold_1",1,32,2000,Static,Cold,Unique,"hello","hell"),
    c!("static_cold_4",4,32,1500,Static,Cold,Unique,"hello","hell"),
    c!("static_cold_12",12,32,1000,Static,Cold,Unique,"hello","hell"),
    c!("static_cold_64",64,32,400,Static,Cold,Unique,"hello","hell"),
    c!("static_warm_12",12,32,1500,Static,Warm,Unique,"hello","hell"),
    c!("static_noquery_12",12,32,3000,Static,Cold,Unique,"",""),
    c!("static_noquery_64",64,32,1500,Static,Cold,Unique,"",""),
    c!("static_long_cold",64,200000,4,Static,Cold,Unique,"hello","hell"),
    c!("static_long_early",64,200000,64,Static,Warm,Unique,"hello","hell"),
    c!("static_long_late",64,200000,24,Static,Warm,Unique,"tailtoken","tailtoke"),
    c!("static_long_miss",64,200000,64,Static,Warm,Unique,"zzzzz","zzzz"),
    c!("static_long_multiword",64,200000,24,Static,Warm,Unique,"hello tailtoken","hell tailtoken"),
    c!("static_mixed_256",256,4096,24,Static,Warm,Mixed,"cafe group","雪 alias"),
    c!("static_mid_1000",1000,1000,32,Static,Warm,Unique,"00007","00008"),
    c!("static_large_10000",10000,1000,6,Static,Warm,Unique,"00007","00008"),
    c!("duplicate_1_cold_miss",1,32,2000,Static,Cold,Duplicate,"zzzzz","zzzz"),
    c!("duplicate_1_warm_miss",1,32,2000,Static,Warm,Duplicate,"zzzzz","zzzz"),
    c!("duplicate_1000_cold_miss",1000,32,100,Static,Cold,Duplicate,"zzzzz","zzzz"),
    c!("duplicate_1000_warm_miss",1000,32,100,Static,Warm,Duplicate,"zzzzz","zzzz"),
    c!("duplicate_50000_cold_miss",50000,32,4,Static,Cold,Duplicate,"zzzzz","zzzz"),
    c!("duplicate_50000_warm_miss",50000,32,8,Static,Warm,Duplicate,"zzzzz","zzzz"),
    c!("duplicate_1_warm_hit",1,32,2000,Static,Warm,Duplicate,"hello","hell"),
    c!("duplicate_1000_warm_hit",1000,32,40,Static,Warm,Duplicate,"hello","hell"),
    c!("duplicate_50000_warm_hit",50000,32,3,Static,Warm,Duplicate,"hello","hell"),
    c!("duplicate_50000_cold_hit",50000,32,3,Static,Cold,Duplicate,"hello","hell"),
    c!("disabled90_50000_miss",50000,32,8,Static,Warm,Disabled90,"zzzzz","zzzz"),
    c!("disabled90_50000_hit",50000,32,5,Static,Warm,Disabled90,"hello","hell"),
    c!("disabled_all_1000",1000,32,100,Static,Warm,DisabledAll,"hello","hell"),
    c!("owned_12_cold",12,32,1000,Owned,Cold,Unique,"00007","00008"),
    c!("owned_12_warm",12,32,1500,Owned,Warm,Unique,"00007","00008"),
    c!("owned_12_replace",12,32,1000,Owned,Life,Unique,"00007","00008"),
    c!("owned_128_mixed",128,128,200,Owned,Warm,Mixed,"cafe group","雪 alias"),
    c!("dynamic_12_fresh_cold",12,32,1000,DynamicFresh,Cold,Unique,"00007","00008"),
    c!("dynamic_12_fresh_warm",12,32,1500,DynamicFresh,Warm,Unique,"00007","00008"),
    c!("dynamic_128_fresh",128,128,200,DynamicFresh,Warm,Mixed,"cafe group","雪 alias"),
    c!("dynamic_128_shared",128,128,200,DynamicShared,Warm,Unique,"00007","00008"),
    c!("dynamic_12_shared",12,32,1500,DynamicShared,Warm,Unique,"00007","00008"),
    c!("static_lifecycle_short",12,32,500,Static,Life,Unique,"00007","00008"),
    c!("static_lifecycle_long",64,200000,4,Static,Life,Unique,"00007","00008"),
    c!("static_full_noquery_12",12,32,4000,Static,OpenClose,Unique,"",""),
    c!("static_full_search_1",1,32,4000,Static,OpenClose,Unique,"hello","hell"),
    c!("static_full_search_12",12,32,4000,Static,OpenClose,Unique,"hello","hell"),
    c!("owned_full_search_12",12,32,3000,Owned,OpenClose,Unique,"00007","00008"),
    c!("dynamic_fresh_full_search_12",12,32,3000,DynamicFresh,OpenClose,Unique,"00007","00008"),
    c!("dynamic_shared_full_search_12",12,32,3000,DynamicShared,OpenClose,Unique,"00007","00008"),
    c!("static_batch_warm_12",12,32,4000,Static,BatchWarm,Unique,"hello","hell"),
    c!("owned_batch_warm_12",12,32,4000,Owned,BatchWarm,Unique,"00007","00008"),
    c!("dynamic_fresh_batch_warm_12",12,32,4000,DynamicFresh,BatchWarm,Unique,"00007","00008"),
    c!("dynamic_shared_batch_warm_12",12,32,4000,DynamicShared,BatchWarm,Unique,"00007","00008"),
    c!("dynamic_12_fresh_life",12,32,1000,DynamicFresh,Life,Unique,"00007","00008"),
    c!("dynamic_12_shared_life",12,32,1000,DynamicShared,Life,Unique,"00007","00008"),
];
fn hash<T: Hash + ?Sized>(x:&T) -> u64 { let mut h=DefaultHasher::new(); x.hash(&mut h); h.finish() }
fn rows(c:&Case) -> Rc<Vec<SelectOption<usize>>> {
    Rc::new((0..c.n).map(|i| {
        let prefix = match c.style {
            Style::Unique => format!("hello {i:05} "),
            Style::Mixed => format!("Café {i:05} 雪 "),
            _ => "hello ".to_owned(),
        };
        let suffix = if c.style==Style::Unique { " tailtoken" } else { "" };
        assert!(prefix.len()+suffix.len()<=c.bytes);
        let mut title=prefix;
        title.extend(std::iter::repeat_n('x',c.bytes-title.len()-suffix.len()));
        title.push_str(suffix);
        assert_eq!(title.len(),c.bytes);
        let (category,search_text)=if c.style==Style::Mixed {
            (Some(format!("Group {}",i%9)),Some(format!("Alias {}",i%13)))
        }else{(None,None)};
        SelectOption{title,value:i,category,search_text,
            disabled:c.style==Style::DisabledAll || (c.style==Style::Disabled90 && i%10!=0)}
    }).collect())
}
trait SelectLike {
    fn new(route:Route, source:Rc<Vec<SelectOption<usize>>>, threshold:f64)->Self;
    fn static_filter(&self,q:&str);
    fn owned_filter(&self,q:&str,rows:Vec<SelectOption<usize>>);
    fn dynamic_filter(&self,q:&str,rows:Rc<Vec<SelectOption<usize>>>);
    fn replace(&self,rows:Vec<SelectOption<usize>>);
    fn reload(&self);
    fn len(&self)->usize;
    fn values(&self)->Vec<usize>;
    fn value_hash(&self)->u64;
}
macro_rules! implementation {
    ($m:ident) => {impl SelectLike for $m::Select<usize> {
        fn new(route:Route,source:Rc<Vec<SelectOption<usize>>>,threshold:f64)->Self { Self::new(route,source,threshold) }
        fn static_filter(&self,q:&str){self.static_filter(q)}
        fn owned_filter(&self,q:&str,rows:Vec<SelectOption<usize>>){self.owned_filter(q,rows)}
        fn dynamic_filter(&self,q:&str,rows:Rc<Vec<SelectOption<usize>>>){self.dynamic_filter(q,rows)}
        fn replace(&self,rows:Vec<SelectOption<usize>>){self.replace(rows)}
        fn reload(&self){self.reload()}
        fn len(&self)->usize{self.len()}
        fn values(&self)->Vec<usize>{self.values()}
        fn value_hash(&self)->u64{self.value_hash()}
    }}
}
implementation!(old); implementation!(new);
enum Input { Static, Owned(Vec<SelectOption<usize>>), Dynamic(Rc<Vec<SelectOption<usize>>>) }
fn input(route:Route,root:&Rc<Vec<SelectOption<usize>>>)->Input {
    match route {
        Route::Static=>Input::Static,
        Route::Owned=>Input::Owned(root.as_ref().clone()),
        Route::DynamicFresh=>Input::Dynamic(Rc::new(root.as_ref().clone())),
        Route::DynamicShared=>Input::Dynamic(root.clone()),
    }
}
fn apply<S:SelectLike>(s:&S,q:&str,v:Input) {
    match v {
        Input::Static=>s.static_filter(q),
        Input::Owned(v)=>s.owned_filter(q,v),
        Input::Dynamic(v)=>s.dynamic_filter(q,v),
    }
}
fn cpu()->u128 {
    let mut t=libc::timespec{tv_sec:0,tv_nsec:0};
    // Measurement-only clock, not production unsafe.
    assert_eq!(unsafe{libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID,&mut t)},0);
    (t.tv_sec as u128)*1_000_000_000+t.tv_nsec as u128
}
fn measured<T>(f:impl FnOnce()->T)->(T,u128,u128) {
    let w=Instant::now();let p=cpu();let value=f();let elapsed=cpu()-p;(value,w.elapsed().as_nanos(),elapsed)
}
fn life<S:SelectLike>(s:&S,c:&Case,root:&Rc<Vec<SelectOption<usize>>>,replacement:Vec<SelectOption<usize>>){
    if c.route==Route::Static {s.static_filter("");s.static_filter(c.q2);}
    s.replace(replacement);s.reload();
    if c.route==Route::Static{s.static_filter(c.q1)}
    else{apply(s,c.q2,input(c.route,root))}
}
fn bench<S:SelectLike>(arm:&str,c:&Case) {
    let root=rows(c);let data_hash=hash(root.as_ref());let(mut wall,mut process,mut checksum)=(0u128,0u128,0u64);
    let mut result_hash=0;let mut final_len=0;
    if c.mode==Mode::Cold {
        for rep in 0..c.reps {
            let indata=input(c.route,&root);
            let (s,w,p)=measured(||{let s=S::new(c.route,root.clone(),c.threshold);apply(&s,c.q1,indata);black_box(s)});
            wall+=w;process+=p;let len=s.len();checksum=checksum.wrapping_mul(65537).wrapping_add(len as u64);
            if rep+1==c.reps{result_hash=s.value_hash();final_len=len}
            drop(s);
        }
    }else if c.mode==Mode::Warm{
        let s=S::new(c.route,root.clone(),c.threshold);
        apply(&s,c.q1,input(c.route,&root));
        for rep in 0..c.reps {
            let q=if rep%2==0{c.q2}else{c.q1};let indata=input(c.route,&root);
            let (_,w,p)=measured(||apply(&s,q,indata));wall+=w;process+=p;
            checksum=checksum.wrapping_mul(65537).wrapping_add(black_box(s.len()) as u64);
        }
        result_hash=s.value_hash();final_len=s.len();
    }else if c.mode==Mode::OpenClose {
        // One aggregate clock; includes provider clone and destruction.
        let (checked,w,p)=measured(||{
            let mut checked=0u64;
            for _ in 0..c.reps {
                let s=S::new(c.route,root.clone(),c.threshold);
                s.static_filter(c.q1);
                if c.q2!=c.q1 {s.static_filter(c.q2);}
                checked=checked.wrapping_mul(65537).wrapping_add(black_box(s.len()) as u64);
                drop(s);
            }
            black_box(checked)
        });
        wall+=w;process+=p;checksum=checked;
        let s=S::new(c.route,root.clone(),c.threshold);
        s.static_filter(c.q1);
        if c.q2!=c.q1 {s.static_filter(c.q2);}
        final_len=s.len();result_hash=s.value_hash();
    }else if c.mode==Mode::BatchWarm {
        const BATCH:usize=32;
        let s=S::new(c.route,root.clone(),c.threshold);
        apply(&s,c.q1,input(c.route,&root));
        let mut offset=0;
        while offset<c.reps {
            let n=(c.reps-offset).min(BATCH);
            let staged:Vec<_>=(0..n).map(|i| {
                let q=if (offset+i)%2==0{c.q2}else{c.q1};
                (q,input(c.route,&root))
            }).collect();
            let (_,w,p)=measured(||{
                for (q,v) in staged {
                    apply(&s,q,v);
                    checksum=checksum.wrapping_mul(65537).wrapping_add(black_box(s.len()) as u64);
                }
            });
            wall+=w;process+=p;offset+=n;
        }
        final_len=s.len();result_hash=s.value_hash();
    }else{
        for rep in 0..c.reps{
            let indata=input(c.route,&root);let replacement=root.as_ref().clone();
            let s=S::new(c.route,root.clone(),c.threshold);apply(&s,c.q1,indata);
            let (_,w,p)=measured(||life(&s,c,&root,replacement));wall+=w;process+=p;
            checksum=checksum.wrapping_mul(65537).wrapping_add(black_box(s.len()) as u64);
            if rep+1==c.reps{result_hash=s.value_hash();final_len=s.len()}
        }
    }
    println!("bench {arm} {} {} {} {} {wall} {process} {checksum} {final_len} {result_hash:016x} {data_hash:016x}",
        c.name,c.n,c.bytes,c.reps);
}
#[cfg(count_alloc)]
mod allocation {
    use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicUsize,Ordering::Relaxed}};
    pub struct Counting;
    static LIVE:AtomicUsize=AtomicUsize::new(0);
    static PEAK:AtomicUsize=AtomicUsize::new(0);
    static CALLS:AtomicUsize=AtomicUsize::new(0);
    static BYTES:AtomicUsize=AtomicUsize::new(0);
    static FREES:AtomicUsize=AtomicUsize::new(0);
    fn add(n:usize){let total=LIVE.fetch_add(n,Relaxed)+n;PEAK.fetch_max(total,Relaxed);CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(n,Relaxed);}
    unsafe impl GlobalAlloc for Counting {
        unsafe fn alloc(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc(l)};if !p.is_null(){add(l.size())}p}
        unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc_zeroed(l)};if !p.is_null(){add(l.size())}p}
        unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)};LIVE.fetch_sub(l.size(),Relaxed);FREES.fetch_add(1,Relaxed);}
        unsafe fn realloc(&self,p:*mut u8,old:Layout,n:usize)->*mut u8{
            let q=unsafe{System.realloc(p,old,n)};
            if !q.is_null(){
                if n>=old.size(){LIVE.fetch_add(n-old.size(),Relaxed);}else{LIVE.fetch_sub(old.size()-n,Relaxed);}
                PEAK.fetch_max(LIVE.load(Relaxed),Relaxed);CALLS.fetch_add(1,Relaxed);BYTES.fetch_add(n,Relaxed);FREES.fetch_add(1,Relaxed);
            }q
        }
    }
    #[global_allocator]static ALLOCATOR:Counting=Counting;
    pub fn reset(){PEAK.store(LIVE.load(Relaxed),Relaxed);CALLS.store(0,Relaxed);BYTES.store(0,Relaxed);FREES.store(0,Relaxed);}
    pub fn now()->[usize;5]{[LIVE.load(Relaxed),PEAK.load(Relaxed),CALLS.load(Relaxed),BYTES.load(Relaxed),FREES.load(Relaxed)]}
}
#[cfg(not(count_alloc))]
mod allocation {
    pub fn reset(){}
    pub fn now()->[usize;5]{
        fn kb(file:&str,name:&str)->usize{
            std::fs::read_to_string(file).ok().and_then(|s|s.lines().find(|l|l.starts_with(name)).and_then(|l|l.split_whitespace().nth(1)?.parse().ok())).expect("Linux proc field")
        }
        [kb("/proc/self/smaps_rollup","Pss_Anon:"),kb("/proc/self/status","VmHWM:"),0,0,0]
    }
}
fn memory<S:SelectLike>(arm:&str,c:&Case) {
    let root=rows(c);let data_hash=hash(root.as_ref());let baseline=allocation::now();allocation::reset();
    let s=S::new(c.route,root.clone(),c.threshold);
    if c.mode==Mode::OpenClose {s.static_filter(c.q1);}
    else {apply(&s,c.q1,input(c.route,&root));}
    let first=allocation::now();
    match c.mode {
        Mode::Cold=>{},
        Mode::Warm|Mode::BatchWarm=>apply(&s,c.q2,input(c.route,&root)),
        Mode::Life=>life(&s,c,&root,root.as_ref().clone()),
        Mode::OpenClose=>{if c.q2!=c.q1{s.static_filter(c.q2);}},
    }
    let end=allocation::now();let len=s.len();let result_hash=s.value_hash();
    drop(s);let release=allocation::now();black_box(root);
    println!("memory {arm} {} {len} {result_hash:016x} {data_hash:016x} {:?} {:?} {:?} {:?}",c.name,baseline,first,end,release);
}
fn parity() {
    for c in CASES {
        let root=rows(c);let a=old::Select::new(c.route,root.clone(),c.threshold);let b=new::Select::new(c.route,root.clone(),c.threshold);
        for q in [c.q1,c.q2,"",c.q1] {
            apply(&a,q,input(c.route,&root));apply(&b,q,input(c.route,&root));
            assert_eq!(a.values(),b.values(),"{} {q:?}",c.name);
            if matches!(c.style,Style::Duplicate|Style::Disabled90|Style::DisabledAll) && (q=="hello"||q=="hell"){
                let expected=match c.style {Style::Disabled90=>c.n.div_ceil(10),Style::DisabledAll=>0,_=>c.n};
                assert_eq!(a.len(),expected,"{} expected tied admission",c.name);
            }
        }
        a.static_filter(c.q1);b.static_filter(c.q1);
        assert_eq!(a.values(),b.values(),"{} provider q1",c.name);
        a.static_filter(c.q2);b.static_filter(c.q2);
        assert_eq!(a.values(),b.values(),"{} provider q2",c.name);
        if c.mode==Mode::Life {
            apply(&a,c.q1,input(c.route,&root));apply(&b,c.q1,input(c.route,&root));
            assert_eq!(a.values(),b.values(),"{} lifecycle initial",c.name);
            if c.route==Route::Static {
                a.static_filter("");b.static_filter("");assert_eq!(a.values(),b.values(),"{} clear",c.name);
                a.static_filter(c.q2);b.static_filter(c.q2);assert_eq!(a.values(),b.values(),"{} re-query",c.name);
            }
            a.replace(root.as_ref().clone());b.replace(root.as_ref().clone());
            assert_eq!(a.values(),b.values(),"{} replacement",c.name);
            a.reload();b.reload();assert_eq!(a.values(),b.values(),"{} reload",c.name);
            if c.route==Route::Static {a.static_filter(c.q1);b.static_filter(c.q1);}
            else {apply(&a,c.q2,input(c.route,&root));apply(&b,c.q2,input(c.route,&root));}
            assert_eq!(a.values(),b.values(),"{} lifecycle",c.name);
        }
        println!("parity {}",c.name);
    }
    let options=vec![
        ("Café 🦀 Session",Some("Group"),Some("first")),
        ("Cafe 🦀 Session",Some("Group"),Some("first")),
        ("Café 🦀 Session",Some("Group"),Some("first")),
        ("",None,Some("timing")),
        ("İstanbul",Some("Other"),None),
        ("Alpha 6.3",None,Some("café")),
        ("雪",Some("Русский"),Some("🧪"))
    ];
    fn keys<'a>(x:&'a (&'static str,Option<&'static str>,Option<&'static str>))->[Option<&'a str>;3]{[Some(x.0),x.1,x.2]}
    let prepared=fuzzy::Targets::new(&options,keys);let mut cache=fuzzy::Cache::default();
    let score=|v:&[f64;3]|v[0]*2.0+v[1]+v[2];
    for threshold in [0.0,0.25,0.9] {
        for q in ["","c","cafe","🦀","group first","first café","tim","istanbul","6.3","missing","雪","Русский","🧪","cafe"] {
            let q=q.to_lowercase();let a_scores=RefCell::new(Vec::new());let b_scores=RefCell::new(Vec::new());
            let a=fuzzy::go_cached(&mut cache,&q,&options,keys,|v|{a_scores.borrow_mut().push(v.map(f64::to_bits));score(v)},threshold);
            let b=fuzzy::go_prepared(&q,&prepared,|v,_,_|{b_scores.borrow_mut().push(v.map(f64::to_bits));score(v)},threshold,usize::MAX);
            assert_eq!(a,b);assert_eq!(a_scores.into_inner(),b_scores.into_inner());
        }
    }
    println!("PARITY_DONE {}",CASES.len());
}
fn main(){
    let args:Vec<_>=std::env::args().collect();
    match args.get(1).map(String::as_str){
        Some("cases")=>for c in CASES{println!("{} {} {} {}",c.name,c.n,c.bytes,c.reps)},
        Some("parity")=>parity(),
        Some(kind @ ("bench"|"memory"))=>{
            assert_eq!(args.len(),4);let c=CASES.iter().find(|x|x.name==args[3]).expect("case");
            match (kind,args[2].as_str()){
                ("bench","old")=>bench::<old::Select<usize>>("old",c),("bench","new")=>bench::<new::Select<usize>>("new",c),
                ("memory","old")=>memory::<old::Select<usize>>("old",c),("memory","new")=>memory::<new::Select<usize>>("new",c),_=>panic!("bad arm"),
            }
        },
        _=>panic!("cases, parity, bench|memory old|new case"),
    }
}
