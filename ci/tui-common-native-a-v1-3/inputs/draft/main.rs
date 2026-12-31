// Headless source-linked draft preview capture/retention phase only.
#![allow(dead_code)]
extern crate self as opencode_util;
pub mod path;
mod media { pub mod model; }
mod uri;
mod old;
mod new;
use base64::Engine;
use media::model::MediaItem;
use serde_json::{Value,json};
use std::{hash::{DefaultHasher,Hash,Hasher},hint::black_box,sync::Arc,time::Instant};

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Update { Skipped, Unchanged{projected:bool}, Replaced{projected:bool} }
impl Update {
    fn entered(self)->bool { self!=Self::Skipped }
    fn projected(self)->bool {
        matches!(self, Self::Unchanged{projected:true}|Self::Replaced{projected:true})
    }
    fn replaced(self)->bool { matches!(self,Self::Replaced{..}) }
}
trait Arm {
    fn new()->Self;
    fn shown(&self)->&[MediaItem];
    fn update(&mut self,prompt:&Value,width:u16,height:u16,enabled:bool,local:bool,
        observe:impl FnMut(&[MediaItem],&[MediaItem]))->Update;
}
macro_rules! arm {
    ($m:ident)=>{impl Arm for $m::State{
        fn new()->Self{Self::new()}
        fn shown(&self)->&[MediaItem]{self.shown.as_slice()}
        fn update(&mut self,prompt:&Value,width:u16,height:u16,enabled:bool,local:bool,
            observe:impl FnMut(&[MediaItem],&[MediaItem]))->Update{
            self.update(prompt,width,height,enabled,local,observe)
        }
    }}
}
arm!(old);arm!(new);

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Scenario { Empty, Sequence, Duplicate, Mixed, Typing, Width, DisabledCold, Toggle, Rename,
    Late, Middle, RemoveFirst, RemoveLast, Reorder }
#[derive(Clone,Copy)]
struct Case { name:&'static str,n:usize,bytes:usize,reps:usize,scenario:Scenario,local:bool }
macro_rules! c {($name:literal,$n:literal,$bytes:expr,$reps:literal,$kind:ident,$local:literal)=>{
    Case{name:$name,n:$n,bytes:$bytes,reps:$reps,scenario:Scenario::$kind,local:$local}
}}
const MIB:usize=1024*1024;
const CASES:&[Case]=&[
    c!("empty_cold",0,0,10000,Empty,false),
    c!("single_cold_1k",1,1024,3000,Sequence,false),
    c!("single_cold_2m",1,2*MIB,24,Sequence,false),
    c!("append_2_1k",2,1024,1500,Sequence,false),
    c!("append_10_4k",10,4096,300,Sequence,false),
    c!("append_10_2m",10,2*MIB,3,Sequence,true),
    c!("append_32_64k",32,65536,12,Sequence,true),
    c!("typing_1_1k",1,1024,10000,Typing,false),
    c!("typing_10_2m",10,2*MIB,3000,Typing,true),
    c!("width_1_1k",1,1024,3000,Width,false),
    c!("width_10_2m",10,2*MIB,4,Width,true),
    c!("disabled_cold_10_2m",10,2*MIB,3000,DisabledCold,true),
    c!("toggle_1_1k",1,1024,3000,Toggle,false),
    c!("toggle_10_2m",10,2*MIB,4,Toggle,true),
    c!("rename_1_1k",1,1024,3000,Rename,false),
    c!("rename_1_2m",1,2*MIB,24,Rename,true),
    c!("late_changed_1_1k",1,1024,3000,Late,false),
    c!("late_changed_1_2m",1,2*MIB,24,Late,true),
    c!("middle_changed_width_1_2m",1,2*MIB,24,Middle,true),
    c!("remove_first_10_4k",10,4096,300,RemoveFirst,false),
    c!("remove_last_10_4k",10,4096,300,RemoveLast,false),
    c!("reorder_10_4k",10,4096,300,Reorder,false),
    c!("duplicate_2_1k",2,1024,2000,Duplicate,false),
    c!("duplicate_10_2m",10,2*MIB,4,Duplicate,true),
    c!("mixed_remote",6,1024,400,Mixed,false),
    c!("mixed_local",6,1024,400,Mixed,true),
];

#[derive(Clone,Copy,Debug)]
enum Edit { None, Insert{at:usize,id:usize}, Remove{at:usize}, Replace{at:usize,id:usize}, Swap{a:usize,b:usize} }
#[derive(Clone,Copy,Debug)]
struct Step { edit:Edit,width:u16,height:u16,enabled:bool }
fn step(edit:Edit)->Step { Step{edit,width:90,height:7,enabled:true} }
struct Script { initial:Vec<usize>, steps:Vec<Step> }
struct Inputs { draft:Value, pool:Vec<Option<Value>>, owners:Vec<usize> }
impl Inputs {
    fn new(files:Vec<Value>)->Self {
        let cap=files.len();
        let mut draft=json!({"files":[]});
        *draft["files"].as_array_mut().unwrap()=Vec::with_capacity(cap);
        Self { draft,pool:files.into_iter().map(Some).collect(),owners:Vec::with_capacity(cap) }
    }
    fn edit(&mut self,edit:Edit) {
        let Self{draft,pool,owners}=self;
        let files=draft["files"].as_array_mut().unwrap();
        match edit {
            Edit::None=>{},
            Edit::Insert{at,id}=>{files.insert(at,pool[id].take().unwrap());owners.insert(at,id);},
            Edit::Remove{at}=>{
                let id=owners.remove(at);assert!(pool[id].is_none());pool[id]=Some(files.remove(at));
            },
            Edit::Replace{at,id}=>{
                let value=pool[id].take().unwrap();
                let old=std::mem::replace(&mut owners[at],id);
                assert!(pool[old].is_none());pool[old]=Some(std::mem::replace(&mut files[at],value));
            },
            Edit::Swap{a,b}=>{files.swap(a,b);owners.swap(a,b);},
        }
    }
    fn rewind(&mut self) {
        let Self{draft,pool,owners}=self;
        let files=draft["files"].as_array_mut().unwrap();
        assert_eq!(owners.len(),files.len());
        for (id,value) in owners.drain(..).zip(files.drain(..)){
            assert!(pool[id].is_none());pool[id]=Some(value);
        }
        assert!(pool.iter().all(Option::is_some));
    }
    fn seed(&mut self,ids:&[usize]){
        assert!(self.owners.is_empty());
        for (at,&id) in ids.iter().enumerate(){self.edit(Edit::Insert{at,id});}
    }
    fn data_hash(&self)->u64 {
        let mut h=DefaultHasher::new();
        self.pool.len().hash(&mut h);
        for v in &self.pool {hash_value(v.as_ref().unwrap(),&mut h);}
        h.finish()
    }
}
fn hash_value(v:&Value,h:&mut DefaultHasher){
    std::mem::discriminant(v).hash(h);
    match v {
        Value::Null=>{}, Value::Bool(v)=>v.hash(h), Value::String(v)=>v.hash(h),
        Value::Number(v)=>{v.as_i64().hash(h);v.as_u64().hash(h);v.as_f64().map(f64::to_bits).hash(h);},
        Value::Array(a)=>{a.len().hash(h);for v in a{hash_value(v,h)}},
        Value::Object(a)=>{a.len().hash(h);for (k,v) in a{k.hash(h);hash_value(v,h)}},
    }
}
fn shown_hash(items:&[MediaItem])->u64 {
    let mut h=DefaultHasher::new();items.len().hash(&mut h);
    for item in items{
        item.id.hash(&mut h);std::mem::discriminant(&item.kind).hash(&mut h);
        item.mime.hash(&mut h);item.uri.hash(&mut h);item.name.hash(&mut h);
        item.path.hash(&mut h);item.source.hash(&mut h);assert!(item.location.is_none());
    }
    h.finish()
}
const PNG:&str="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";
#[derive(Clone,Copy)]
enum ImageVariant { Normal, Rename, Late, Middle }
fn image(id:usize,bytes:usize,variant:ImageVariant)->Value {
    // Same legal producer shape as actual pasted PNGs. Decoders ignore the
    // trailing bytes; no file IO or pixel decoding is performed by this phase.
    let mut data=base64::engine::general_purpose::STANDARD.decode(PNG).unwrap();
    assert!(bytes>data.len()+1);data.resize(bytes,(id+1) as u8);
    match variant {
        ImageVariant::Late=>data[bytes-1]^=0x7f,
        ImageVariant::Middle=>data[bytes/2]^=0x7f,
        _=>{},
    }
    let name=if matches!(variant,ImageVariant::Rename){format!("renamed_{id}.png")}else{format!("shot_{id}.png")};
    let label=if matches!(variant,ImageVariant::Rename){format!("[Image {}]",100+id)}else{format!("[Image {}]",id+1)};
    let path=format!("/tmp/draft-phase/{name}");
    let raw=uri::inline_data_uri("image/png",&data);
    assert_eq!(raw.len(),22+base64::encoded_len(bytes,true).unwrap());
    // The producer moves its URI into the draft Value; never clone this
    // large input just to construct the fixture.
    let mut file=serde_json::Map::new();
    file.insert("uri".into(),Value::String(raw));
    file.insert("name".into(),Value::String(name));
    file.insert("path".into(),Value::String(path));
    file.insert("mention".into(),json!({"text":label,"start":id*16,"end":id*16+9}));
    Value::Object(file)
}
fn setup(c:&Case)->(Inputs,Script) {
    use Scenario::*;
    let fresh=matches!(c.scenario,Empty|Sequence|Duplicate|Mixed|DisabledCold);
    if c.scenario!=Mixed {
        assert!(c.n<=32 && c.n*c.bytes<=20*MIB,"local multi-paste producer budget");
    }
    let mut files:Vec<_>=match c.scenario {
        Empty=>Vec::new(),
        Duplicate=>(0..c.n).map(|_|image(0,c.bytes,ImageVariant::Normal)).collect(),
        Mixed=>vec![
            json!({"uri":"data:application/pdf;base64,AA==","name":"skip.pdf","mention":{"text":"[PDF 1]"}}),
            image(1,c.bytes,ImageVariant::Normal),
            json!({"uri":"file:///tmp/remote.mp4","name":"remote.mp4","mention":{"text":"[Video 1]"}}),
            json!({"uri":"file:///tmp/local.mp4","path":"/tmp/local.mp4","name":"local.mp4"}),
            Value::Null,
            image(2,c.bytes,ImageVariant::Normal),
        ],
        _=>(0..c.n).map(|i|image(i,c.bytes,ImageVariant::Normal)).collect(),
    };
    let initial=if fresh{Vec::new()}else{(0..files.len()).collect()};
    let steps=match c.scenario {
        Empty=>vec![step(Edit::None)],
        Sequence|Duplicate|Mixed|DisabledCold=>(0..files.len()).map(|id|
            Step{enabled:c.scenario!=DisabledCold,..step(Edit::Insert{at:id,id})}).collect(),
        Typing=>vec![step(Edit::None)],
        Width=>vec![Step{width:91,..step(Edit::None)},step(Edit::None)],
        Toggle=>vec![Step{enabled:false,..step(Edit::None)},step(Edit::None)],
        Rename|Late|Middle=>{
            assert_eq!(c.n,1);
            let variant=match c.scenario{Rename=>ImageVariant::Rename,Late=>ImageVariant::Late,_=>ImageVariant::Middle};
            files.push(image(0,c.bytes,variant));
            if c.scenario==Middle {
                let a=files[0]["uri"].as_str().unwrap().as_bytes();
                let b=files[1]["uri"].as_str().unwrap().as_bytes();
                assert_ne!(a,b);assert_eq!(a.len(),b.len());
                assert_eq!(&a[..512],&b[..512]);assert_eq!(&a[a.len()-512..],&b[b.len()-512..]);
            }
            vec![Step{width:if c.scenario==Middle{91}else{90},..step(Edit::Replace{at:0,id:1})},
                 step(Edit::Replace{at:0,id:0})]
        },
        RemoveFirst|RemoveLast=>{
            let at=if c.scenario==RemoveFirst{0}else{c.n-1};
            vec![step(Edit::Remove{at}),step(Edit::Insert{at,id:at})]
        },
        Reorder=>vec![step(Edit::Swap{a:0,b:c.n-1}),step(Edit::Swap{a:0,b:c.n-1})],
    };
    assert!(!steps.is_empty());
    (Inputs::new(files),Script{initial,steps})
}
fn warm<S:Arm>(s:&mut S,input:&mut Inputs,script:&Script,local:bool) {
    if !script.initial.is_empty() {
        input.seed(&script.initial);
        let u=s.update(&input.draft,90,7,true,local,|_,_|{});
        assert!(u.projected());
    }
}
fn apply<S:Arm>(s:&mut S,input:&mut Inputs,st:Step,local:bool,
    observe:impl FnMut(&[MediaItem],&[MediaItem]))->Update {
    input.edit(st.edit);
    s.update(&input.draft,st.width,st.height,st.enabled,local,observe)
}
#[derive(Default,Debug,PartialEq,Eq,Clone,Copy)]
struct Requests { preview:u64, gate:u64, projection:u64, replaced:u64, items:u64, uri_requests:u64,
    uri_requested_bytes:u64, reused_uris:u64, reused_uri_bytes:u64 }
impl Requests {
    fn action(&mut self,u:Update) {
        self.preview+=1;self.gate+=u.entered() as u64;self.projection+=u.projected() as u64;
        self.replaced+=u.replaced() as u64;
    }
    fn projected(&mut self,is_new:bool,prior:&[MediaItem],next:&[MediaItem]){
        self.items+=next.len() as u64;
        for (at,item) in next.iter().enumerate(){
            let p=prior.get(at);
            let same=p.is_some_and(|p|p.uri.as_ref()==item.uri.as_ref());
            let shared=p.is_some_and(|p|Arc::ptr_eq(&p.uri,&item.uri));
            assert_eq!(shared,is_new&&same,"positional exact URI owner only");
            if shared {self.reused_uris+=1;self.reused_uri_bytes+=item.uri.len() as u64;}
            else {self.uri_requests+=1;self.uri_requested_bytes+=item.uri.len() as u64;}
        }
    }
    fn control(self)->[u64;4]{[self.preview,self.gate,self.projection,self.replaced]}
    fn json(self)->Value {json!({"preview":self.preview,"gate":self.gate,"projection":self.projection,
        "replaced":self.replaced,"items":self.items,"uri_requests":self.uri_requests,
        "uri_requested_bytes":self.uri_requested_bytes,"reused_uris":self.reused_uris,
        "reused_uri_bytes":self.reused_uri_bytes})}
}
fn cycle<S:Arm>(s:&mut S,input:&mut Inputs,script:&Script,local:bool,requests:&mut Requests,checksum:&mut u64){
    for &st in &script.steps{
        let u=apply(s,input,st,local,|_,_|{});
        requests.action(u);*checksum=checksum.wrapping_mul(65537).wrapping_add(black_box(s.shown().len()) as u64);
        black_box(s.shown());
    }
}
fn cpu()->u64 {
    let mut t=libc::timespec{tv_sec:0,tv_nsec:0};
    // Measurement-only clock, not production unsafe.
    assert_eq!(unsafe{libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID,&mut t)},0);
    t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64
}
fn measure(f:impl FnOnce())->(u64,u64){let w=Instant::now();let p=cpu();f();let elapsed=cpu()-p;(w.elapsed().as_nanos() as u64,elapsed)}
fn bench<S:Arm>(arm:&str,c:&Case){
    let (mut input,script)=setup(c);
    let data_hash=input.data_hash();let(mut requests,mut checksum)=(Requests::default(),0);
    // One aggregate clock. The same prebuilt draft Values are moved into and out
    // of the draft, never deep-cloned inside timing. Cold timing includes open,
    // projection and drop; warmed timing starts after one real initial projection.
    let (wall,process,hash,items) = if script.initial.is_empty(){
        let (wall,process)=measure(||for _ in 0..c.reps {
            let mut s=S::new();cycle(&mut s,&mut input,&script,c.local,&mut requests,&mut checksum);
            drop(s);input.rewind();
        });
        let mut s=S::new();let(mut check,mut digest)=(Requests::default(),0);
        cycle(&mut s,&mut input,&script,c.local,&mut check,&mut digest);
        (wall,process,shown_hash(s.shown()),s.shown().len())
    }else{
        let mut s=S::new();warm(&mut s,&mut input,&script,c.local);
        let (wall,process)=measure(||for _ in 0..c.reps {
            cycle(&mut s,&mut input,&script,c.local,&mut requests,&mut checksum);
        });
        assert_eq!(input.owners,script.initial,"warm script reversible");
        (wall,process,shown_hash(s.shown()),s.shown().len())
    };
    println!("{}",json!({"mode":"bench","arm":arm,"case":c.name,"wall_ns":wall,"cpu_ns":process,
        "reps":c.reps,"requests":requests.control(),"checksum":checksum,"items":items,
        "result_hash":format!("{hash:016x}"),"data_hash":format!("{data_hash:016x}")}));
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
fn memory<S:Arm>(arm:&str,c:&Case){
    let (mut input,script)=setup(c);let data_hash=input.data_hash();
    let mut s=S::new();warm(&mut s,&mut input,&script,c.local);
    let mut during=Vec::with_capacity(script.steps.len());
    let mut after=Vec::with_capacity(script.steps.len());
    let mut requests=Requests::default();
    let baseline=allocation::now();allocation::reset();
    for (at,&st) in script.steps.iter().enumerate(){
        let u=apply(&mut s,&mut input,st,c.local,|prior,next|{
            // Both vectors are still alive at this real comparison boundary.
            during.push((at,allocation::now()));
            requests.projected(arm=="new",prior,next);
        });
        requests.action(u);after.push(allocation::now());
    }
    let retained=allocation::now();let hash=shown_hash(s.shown());let items=s.shown().len();
    drop(s);let release=allocation::now();black_box(&input);
    println!("{}",json!({"mode":"memory","arm":arm,"case":c.name,"data_hash":format!("{data_hash:016x}"),
        "result_hash":format!("{hash:016x}"),"items":items,"requests":requests.json(),
        "baseline":baseline,"during":during,"after":after,"retained":retained,"release":release}));
}
fn parity(){
    for c in CASES{
        let (mut a_in,script)=setup(c);let (mut b_in,b_script)=setup(c);
        assert_eq!(a_in.data_hash(),b_in.data_hash());
        let mut a=old::State::new();let mut b=new::State::new();
        warm(&mut a,&mut a_in,&script,c.local);warm(&mut b,&mut b_in,&b_script,c.local);
        assert!(a.shown()==b.shown(),"{} initial",c.name);
        let(mut ar,mut br)=(Requests::default(),Requests::default());
        for (at,&st) in script.steps.iter().enumerate(){
            let au=apply(&mut a,&mut a_in,st,c.local,|prior,next|ar.projected(false,prior,next));
            let bu=apply(&mut b,&mut b_in,st,c.local,|prior,next|br.projected(true,prior,next));
            ar.action(au);br.action(bu);
            assert_eq!(au,bu,"{} step {at}",c.name);
            assert!(a.shown()==b.shown(),"{} step {at} exact MediaItem projection",c.name);
        }
        assert_eq!(ar.control(),br.control());
        assert_eq!(ar.items,br.items);assert_eq!(ar.uri_requested_bytes,br.uri_requested_bytes+br.reused_uri_bytes);
        if c.name=="append_10_2m"{
            let bytes=(22+base64::encoded_len(2*MIB,true).unwrap()) as u64;
            assert_eq!((ar.uri_requests,br.uri_requests,br.reused_uris),(55,10,45));
            assert_eq!((ar.uri_requested_bytes,br.uri_requested_bytes,br.reused_uri_bytes),(55*bytes,10*bytes,45*bytes));
        }
        if c.name=="duplicate_10_2m"{
            assert_eq!((ar.uri_requests,br.uri_requests,br.reused_uris),(10,1,9));
        }
        if c.scenario==Scenario::DisabledCold{assert_eq!((ar.projection,br.projection,a.shown().len()),(0,0,0));}
        if c.scenario==Scenario::Middle||c.scenario==Scenario::Late{assert_eq!(br.reused_uris,0);}
        if c.scenario==Scenario::Rename{assert_eq!(br.reused_uris,2);}
        println!("parity {}",c.name);
    }
    println!("PARITY_DONE {}",CASES.len());
}
fn main(){
    let args:Vec<_>=std::env::args().collect();
    match args.get(1).map(String::as_str){
        Some("cases")=>{
            let rows:Vec<_>=CASES.iter().map(|c|json!({"name":c.name,"n":c.n,"bytes":c.bytes,
                "reps":c.reps,"scenario":format!("{:?}",c.scenario),"local":c.local})).collect();
            println!("{}",json!(rows));
        },
        Some("parity")=>parity(),
        Some(kind @ ("bench"|"memory"))=>{
            assert_eq!(args.len(),4);let c=CASES.iter().find(|c|c.name==args[3]).expect("case");
            match (kind,args[2].as_str()){
                ("bench","old")=>bench::<old::State>("old",c),("bench","new")=>bench::<new::State>("new",c),
                ("memory","old")=>memory::<old::State>("old",c),("memory","new")=>memory::<new::State>("new",c),
                _=>panic!("unknown arm"),
            }
        },
        _=>panic!("cases, parity, bench|memory old|new case"),
    }
}
