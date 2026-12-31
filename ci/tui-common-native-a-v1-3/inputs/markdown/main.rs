//! Headless source-linked archive Value decode / actual clipboard writer.
//! Setup is one retained raw body; no HTTP, Core, UI, or disk-write timing.
#![allow(dead_code)]
mod old;
mod new;
mod product_cases;
pub mod session_list;
mod dialogs { pub use crate::session_list; }

use opencode_api::error::Error;
use serde_json::{Value,json};
use std::{fmt::Write as _,hash::{DefaultHasher,Hash,Hasher},hint::black_box,time::Instant};

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Scenario {
    Plain, Tool, Reasoning, Mixed, Wide, EarlyRoot, EarlyData, LateExtra, LateReserved,
    DuplicateMessages, DuplicateData, BadDuplicate, RawFirst, NumberFirst, Surrogate,
    InvalidNumber, InvalidString, Trailer, SurrogateVisible, SurrogateDuplicate, InvalidEarlierDuplicate, RawEscaped,
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Phase { Decode, Clipboard, Json }
#[derive(Clone,Copy)]
struct Case {
    name:&'static str,n:usize,bytes:usize,reps:usize,scenario:Scenario,
    thinking:bool,tools:bool,phase:Phase,primary:Option<bool>,
}
macro_rules! c {($name:literal,$n:literal,$bytes:literal,$reps:literal,$scenario:ident,$thinking:literal,$tools:literal,$phase:ident,$primary:expr)=>{
    Case{name:$name,n:$n,bytes:$bytes,reps:$reps,scenario:Scenario::$scenario,
        thinking:$thinking,tools:$tools,phase:Phase::$phase,primary:$primary}
}}
const CASES:&[Case]=&[
    c!("empty_00",0,0,20000,Plain,false,false,Decode,Some(true)),
    c!("empty_01",0,0,20000,Plain,false,true,Decode,Some(true)),
    c!("empty_10",0,0,20000,Plain,true,false,Decode,Some(true)),
    c!("empty_11",0,0,20000,Plain,true,true,Decode,None),
    c!("empty_json",0,0,20000,Plain,true,true,Json,None),
    c!("plain_1_00",1,32,15000,Plain,false,false,Decode,Some(true)),
    c!("plain_1_11",1,32,15000,Plain,true,true,Decode,None),
    c!("tool_1_1k_00",1,1024,5000,Tool,false,false,Decode,Some(true)),
    c!("tool_1_1k_01",1,1024,5000,Tool,false,true,Decode,Some(true)),
    c!("tool_1_1k_10",1,1024,5000,Tool,true,false,Decode,Some(true)),
    c!("tool_1_1k_11",1,1024,5000,Tool,true,true,Decode,None),
    c!("tool_10_1k_00",10,1024,600,Tool,false,false,Decode,Some(true)),
    c!("tool_10_1k_01",10,1024,600,Tool,false,true,Decode,Some(true)),
    c!("tool_10_1k_10",10,1024,600,Tool,true,false,Decode,Some(true)),
    c!("tool_10_1k_11",10,1024,600,Tool,true,true,Decode,None),
    c!("plain_50_00",50,32,400,Plain,false,false,Decode,Some(true)),
    c!("plain_1000_00",1000,32,30,Plain,false,false,Decode,Some(true)),
    c!("plain_10000_00",10000,32,3,Plain,false,false,Decode,Some(true)),
    c!("reasoning_100_16k_00",100,16384,20,Reasoning,false,false,Decode,Some(true)),
    c!("reasoning_100_16k_10",100,16384,20,Reasoning,true,false,Decode,Some(true)),
    c!("tool_100_200k_00",100,199968,4,Tool,false,false,Decode,Some(true)),
    c!("tool_100_200k_01",100,199968,4,Tool,false,true,Decode,Some(true)),
    c!("tool_100_200k_11",100,199968,4,Tool,true,true,Decode,None),
    c!("tool_100_200k_json",100,199968,4,Tool,true,true,Json,None),
    c!("tool_500_200k_00",500,199968,2,Tool,false,false,Decode,Some(true)),
    c!("tool_500_200k_10",500,199968,2,Tool,true,false,Decode,Some(true)),
    c!("mixed_100_4k_00",100,4096,60,Mixed,false,false,Decode,Some(true)),
    c!("mixed_100_4k_01",100,4096,60,Mixed,false,true,Decode,Some(true)),
    c!("mixed_100_4k_10",100,4096,60,Mixed,true,false,Decode,Some(true)),
    c!("mixed_100_4k_11",100,4096,60,Mixed,true,true,Decode,None),
    c!("wide_one_50tool_200k_00",50,199968,8,Wide,false,false,Decode,Some(true)),
    c!("wide_one_50tool_200k_11",50,199968,8,Wide,true,true,Decode,None),
    c!("early_root_1_1k",1,1024,5000,EarlyRoot,false,false,Decode,Some(false)),
    c!("early_data_10_1k",10,1024,600,EarlyData,false,false,Decode,Some(false)),
    c!("early_root_100_64k",100,65536,12,EarlyRoot,false,false,Decode,Some(false)),
    c!("early_data_100_64k",100,65536,12,EarlyData,false,false,Decode,Some(false)),
    c!("late_extra_100_64k",100,65536,12,LateExtra,false,false,Decode,Some(true)),
    c!("late_reserved_100_64k",100,65536,12,LateReserved,false,false,Decode,Some(true)),
    c!("duplicate_messages_100_64k",100,65536,12,DuplicateMessages,false,false,Decode,Some(true)),
    c!("duplicate_data_100_64k",100,65536,12,DuplicateData,false,false,Decode,Some(true)),
    c!("bad_duplicate_1_1k",1,1024,3000,BadDuplicate,false,false,Decode,Some(false)),
    c!("bad_duplicate_100_64k",100,65536,6,BadDuplicate,false,false,Decode,Some(false)),
    c!("first_raw",0,0,10000,RawFirst,false,false,Decode,Some(false)),
    c!("first_number",0,0,10000,NumberFirst,false,false,Decode,Some(false)),
    c!("surrogate_1_1k",1,1024,2000,Surrogate,false,false,Decode,Some(false)),
    c!("surrogate_50_4k",50,4096,60,Surrogate,false,false,Decode,Some(false)),
    c!("invalid_number_50_4k",50,4096,60,InvalidNumber,false,false,Decode,Some(false)),
    c!("invalid_string_50_4k",50,4096,60,InvalidString,false,false,Decode,Some(false)),
    c!("trailer_10_1k",10,1024,600,Trailer,false,false,Decode,Some(true)),
    c!("clipboard_empty_00",0,0,8000,Plain,false,false,Clipboard,Some(true)),
    c!("clipboard_one_tool_1k_00",1,1024,3000,Tool,false,false,Clipboard,Some(true)),
    c!("clipboard_one_tool_1k_11",1,1024,3000,Tool,true,true,Clipboard,None),
    c!("clipboard_mixed_100_4k_00",100,4096,40,Mixed,false,false,Clipboard,Some(true)),
    c!("clipboard_mixed_100_4k_11",100,4096,40,Mixed,true,true,Clipboard,None),
    c!("clipboard_tool_500_200k_00",500,199968,2,Tool,false,false,Clipboard,Some(true)),
    c!("clipboard_tool_100_200k_11",100,199968,3,Tool,true,true,Clipboard,None),
    c!("surrogate_visible_50_4k",50,4096,60,SurrogateVisible,false,false,Decode,Some(false)),
    c!("surrogate_earlier_duplicate_50_4k",50,4096,60,SurrogateDuplicate,false,false,Decode,Some(false)),
    c!("invalid_earlier_duplicate_100_64k",100,65536,6,InvalidEarlierDuplicate,false,false,Decode,Some(false)),
    c!("first_raw_escaped",0,0,10000,RawEscaped,false,false,Decode,Some(false)),
];

// Same typed session fields as the native action fixture and Core SessionCard.
const INFO:&str=r#"{"id":"ses_fixture","projectID":"project","location":{"directory":"/project"},"agent":"proteus","model":{"providerID":"p","id":"m"},"cost":0,"tokens":{"input":0,"output":0,"reasoning":0,"cache":{"read":0,"write":0}},"time":{"created":1772539200000,"updated":1772542800000},"title":"Fixture archive"}"#;
const BLOCK:&str="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-";
fn payload(out:&mut String,bytes:usize){
    for _ in 0..bytes/BLOCK.len(){out.push_str(BLOCK);}
    out.push_str(&BLOCK[..bytes%BLOCK.len()]);
}
fn user(out:&mut String,id:usize,bytes:usize){
    write!(out,r#"{{"id":"msg_{id}","type":"user","time":{{"created":1772539200000}},"text":""#).unwrap();
    payload(out,bytes);
    out.push_str(r#"","files":[],"agents":[]}"#);
}
fn assistant_start(out:&mut String,id:usize){
    write!(out,r#"{{"id":"msg_{id}","type":"assistant","agent":"proteus","time":{{"created":1772539200000,"completed":1772539201000}},"model":{{"providerID":"p","id":"m"}},"content":["#).unwrap();
}
fn assistant_end(out:&mut String){out.push_str(r#"],"finish":"stop"}"#);}
fn tool(out:&mut String,id:usize,bytes:usize){
    // Core history::tool completed shape: one tool per assistant row in its
    // archive projection. The ASCII result stays below Core's 200,000B cap.
    assert!(bytes<=199_968);
    write!(out,r#"{{"type":"tool","id":"call_{id}","name":"read","state":{{"status":"completed","input":{{"filePath":"fixture.txt","start":1}},"content":[{{"type":"text","text":""#).unwrap();
    payload(out,bytes);
    out.push_str(r#""}]},"time":{"created":1772539200000,"ran":1772539200500,"completed":1772539201000}}"#);
}
fn text(out:&mut String,kind:&str,bytes:usize){
    write!(out,r#"{{"type":"{kind}","text":""#).unwrap();payload(out,bytes);out.push_str(r#""}"#);
}
fn row(out:&mut String,id:usize,bytes:usize,scenario:Scenario){
    if scenario==Scenario::Plain { user(out,id,bytes);return; }
    assistant_start(out,id);
    match scenario {
        Scenario::Tool=>tool(out,id,bytes),
        Scenario::Reasoning=>text(out,"reasoning",bytes),
        Scenario::Mixed=>match id%3{
            0=>tool(out,id,bytes),1=>text(out,"reasoning",bytes),_=>text(out,"text",bytes),
        },
        _=>unreachable!(),
    }
    assistant_end(out);
}
fn rows(out:&mut String,c:&Case){
    out.push('[');
    let conversation=c.n>0 && c.scenario!=Scenario::Plain;
    if conversation{user(out,0,32);out.push(',');}
    if c.scenario==Scenario::Wide {
        // External-compatible stress only: a single row retaining many
        // tools, unlike Core's one-item archive projection.
        assistant_start(out,1);
        for id in 0..c.n {if id>0{out.push(',');}tool(out,id+1,c.bytes);}
        assistant_end(out);
    } else {
        let kind=match c.scenario {
            Scenario::Plain|Scenario::Reasoning|Scenario::Mixed=>c.scenario,
            _=>Scenario::Tool,
        };
        for id in 0..c.n {if id>0{out.push(',');}row(out,id+(if conversation{1}else{0}),c.bytes,kind);}
        match c.scenario {
            Scenario::Surrogate|Scenario::SurrogateVisible|Scenario::SurrogateDuplicate|
            Scenario::InvalidNumber|Scenario::InvalidEarlierDuplicate|Scenario::InvalidString=>{
                if c.n>0{out.push(',');}
                out.push_str(match c.scenario{
                    Scenario::Surrogate|Scenario::SurrogateDuplicate=>r#"{"type":"assistant","content":[{"type":"reasoning","text":"\ud800"}]}"#,
                    Scenario::SurrogateVisible=>r#"{"type":"assistant","content":[{"type":"text","text":"\ud800"}]}"#,
                    Scenario::InvalidNumber|Scenario::InvalidEarlierDuplicate=>r#"{"type":"assistant","content":[{"type":"tool","value":1e999}]}"#,
                    Scenario::InvalidString=>r#"{"type":"assistant","content":[{"type":"reasoning","text":"\q"}]}"#,
                    _=>unreachable!(),
                });
            }
            _=>{},
        }
    }
    if conversation {
        out.push(',');assistant_start(out,c.n+1);text(out,"text",32);assistant_end(out);
        out.push_str(r#",{"id":"msg_idle","type":"idle","outcome":"succeeded","time":{"created":1772539201000}}"#);
    }
    out.push(']');
}
fn data(out:&mut String,c:&Case){
    out.push('{');
    if c.scenario==Scenario::EarlyData{out.push_str(r#""extra":null,"#);}
    out.push_str(r#""info":"#);out.push_str(INFO);out.push_str(r#","messages":"#);rows(out,c);
    match c.scenario {
        Scenario::LateExtra=>out.push_str(r#","extra":{"revision":17,"source":"external"}"#),
        Scenario::LateReserved=>out.push_str(r#","$serde_json::private::RawValue":"ordinary","$serde_json::private::Number":"ordinary""#),
        Scenario::DuplicateMessages|Scenario::BadDuplicate|Scenario::SurrogateDuplicate|Scenario::InvalidEarlierDuplicate=>{
            if c.scenario==Scenario::BadDuplicate{out.push_str(r#","messages":{}"#);}
            out.push_str(r#","messages":[{"type":"user","text":"last"}]"#);
        }
        _=>{},
    }
    out.push('}');
}
fn input(c:&Case)->Vec<u8>{
    let bytes=c.n.checked_mul(c.bytes).unwrap();
    assert!(bytes<=100_000_000);
    if c.scenario==Scenario::RawFirst{return br#"{"$serde_json::private::RawValue":"{\"data\":{\"info\":{},\"messages\":[]}}"}"#.to_vec();}
    if c.scenario==Scenario::RawEscaped{return br#"{"\u0024serde_json::private::RawValue":"{\"data\":{\"info\":{},\"messages\":[]}}"}"#.to_vec();}
    if c.scenario==Scenario::NumberFirst{return br#"{"$serde_json::private::Number":"1"}"#.to_vec();}
    // One final raw body; reserve enough for each row's small metadata and
    // ASCII text without constructing/cloning another large Value fixture.
    let per_row=match c.scenario {
        Scenario::Plain=>112, Scenario::Reasoning=>224, Scenario::Wide=>384, _=>448,
    };
    let capacity=bytes+c.n*per_row+4096;
    let mut out=String::with_capacity(capacity);
    let initial_capacity=out.capacity();
    out.push('{');
    if c.scenario==Scenario::EarlyRoot{out.push_str(r#""extra":null,"#);}
    out.push_str(r#""data":"#);data(&mut out,c);
    match c.scenario {
        Scenario::LateExtra=>out.push_str(r#","extra":{"future":true}"#),
        Scenario::LateReserved=>out.push_str(r#","$serde_json::private::RawValue":"ordinary""#),
        Scenario::DuplicateData=>{
            out.push_str(r#","data":{"info":"#);out.push_str(INFO);out.push_str(r#","messages":[{"type":"user","text":"last"}]}"#);
        }
        _=>{},
    }
    out.push('}');
    if c.scenario==Scenario::Trailer{out.push_str(" ignored");}
    assert!(out.len()<=capacity);
    assert_eq!(out.capacity(),initial_capacity, "fixture setup grew");
    out.into_bytes()
}

type Parse=fn(&[u8],bool,bool,bool)->Result<Value,Error>;
type Writer=fn(Value,bool,bool)->Option<String>;
#[derive(Clone,Copy)]
struct Arm{parse:Parse,write:Writer}
const OLD:Arm=Arm{parse:old::parse,write:old::output};
const NEW:Arm=Arm{parse:new::parse,write:new::output};
fn parse(a:Arm,c:&Case,bytes:&[u8])->Result<Value,Error>{
    (a.parse)(black_box(bytes),black_box(c.thinking),black_box(c.tools),black_box(c.phase==Phase::Json))
}
fn finish(a:Arm,c:&Case,value:Result<Value,Error>)->Result<String,String>{
    let value=value.map_err(|e|format!("{}:{}",e.reason(),e))?;
    if c.phase==Phase::Json{
        serde_json::to_string(&value).map_err(|e|e.to_string())
    }else{
        (a.write)(value,c.thinking,c.tools).ok_or_else(||"cannot write".to_owned())
    }
}
enum Held { Tree(Result<Value,Error>), Clipboard(Result<String,String>) }
fn run(a:Arm,c:&Case,bytes:&[u8])->Held{
    let value=parse(a,c,bytes);
    if c.phase==Phase::Clipboard{Held::Clipboard(finish(a,c,value))}
    else{Held::Tree(value)}
}
fn outcome(a:Arm,c:&Case,bytes:&[u8])->Result<String,String>{finish(a,c,parse(a,c,bytes))}
fn digest<T:Hash+?Sized>(x:&T)->String{let mut h=DefaultHasher::new();x.hash(&mut h);format!("{:016x}",h.finish())}
fn primary(c:&Case,bytes:&[u8])->Option<bool>{
    let expected=c.primary?;
    let observed=new::primary(bytes,c.thinking,c.tools).is_ok();
    assert_eq!(observed,expected,"{} primary",c.name);
    if matches!(c.scenario,Scenario::Surrogate|Scenario::SurrogateVisible|Scenario::SurrogateDuplicate){
        let repaired=opencode_api_types::de::well_formed(bytes).expect("surrogate repair");
        assert!(new::primary(&repaired,c.thinking,c.tools).is_ok());
    }
    Some(observed)
}
fn validate(c:&Case,result:&Result<String,String>){
    let expected=!matches!(c.scenario,Scenario::NumberFirst|Scenario::InvalidNumber|Scenario::InvalidString|Scenario::InvalidEarlierDuplicate);
    assert_eq!(result.is_ok(),expected,"{} valid shape",c.name);
    if let Ok(output)=result{
        if c.phase!=Phase::Json && !matches!(c.scenario,Scenario::RawFirst|Scenario::RawEscaped){
            assert!(output.starts_with("# Fixture archive\n"),"{} typed session title",c.name);
        }
        if c.scenario==Scenario::SurrogateVisible{assert!(output.contains('\u{fffd}'));}
    }
}
fn identity(a:Arm,c:&Case,bytes:&Vec<u8>)->Value{
    let result=outcome(a,c,bytes);
    validate(c,&result);
    let n=match &result {Ok(s)|Err(s)=>s.len()};
    json!({"data_hash":digest(bytes.as_slice()),"body_bytes":bytes.len(),"body_capacity":bytes.capacity(),"result_hash":digest(&result),
        "result_bytes":n,"ok":result.is_ok(),"primary":primary(c,bytes)})
}
fn cpu()->u64{
    let mut t=libc::timespec{tv_sec:0,tv_nsec:0};
    // Fixture-only Linux thread CPU clock.
    assert_eq!(unsafe{libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID,&mut t)},0);
    t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64
}
fn bench(name:&str,a:Arm,c:&Case){
    let bytes=input(c);
    let w=Instant::now();let p=cpu();
    for _ in 0..c.reps{let result=run(a,c,&bytes);black_box(&result);drop(result);}
    let process=cpu()-p;let wall=w.elapsed().as_nanos() as u64;
    println!("{}",json!({"mode":"bench","arm":name,"case":c.name,"reps":c.reps,
        "wall_ns":wall,"cpu_ns":process,"identity":identity(a,c,&bytes)}));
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
fn memory(name:&str,a:Arm,c:&Case){
    let bytes=input(c);
    let baseline=allocation::now();allocation::reset();
    let result=run(a,c,&bytes);black_box(&result);
    let retained=allocation::now();drop(result);
    let release=allocation::now();
    // The semantic writer/parity check and primary probe are separate,
    // after all requested-heap and sampled OS readings have completed.
    println!("{}",json!({"mode":"memory","arm":name,"case":c.name,"baseline":baseline,
        "retained":retained,"release":release,"identity":identity(a,c,&bytes)}));
}
fn parity(){
    for c in CASES{
        let bytes=input(c);
        // Hold outputs, not two full decoded trees. Compare complete text
        // rather than hashes. Never print input bodies or rendered output.
        let a=outcome(OLD,c,&bytes);let b=outcome(NEW,c,&bytes);
        assert!(a==b,"{} exact output/error differs",c.name);validate(c,&a);drop((a,b));
        primary(c,&bytes);
        println!("parity {}",c.name);
    }
    for (i,bytes) in product_cases::PRODUCT_CASES.iter().enumerate(){
        for thinking in [false,true]{for tools in [false,true]{
            let c=Case{name:"product",n:0,bytes:0,reps:1,scenario:Scenario::Plain,thinking,tools,
                phase:Phase::Clipboard,primary:None};
            assert!(outcome(OLD,&c,bytes)==outcome(NEW,&c,bytes),"product case {i}, thinking={thinking}, tools={tools}");
        }}
    }
    println!("PRODUCT_PARITY_DONE {}",product_cases::PRODUCT_CASES.len()*4);
    // Total JSON container depth is exactly the given depth: root/data/
    // messages/assistant/content/item are six before the nested arrays.
    for depth in [127usize,128,129] {
        let mut s=String::from(r#"{"data":{"info":{},"messages":[{"type":"assistant","content":[{"type":"tool","unknown":"#);
        for _ in 6..depth{s.push('[');}s.push('0');for _ in 6..depth{s.push(']');}
        s.push_str(r#"}]}]}}"#);
        for thinking in [false,true]{for tools in [false,true]{
            let c=Case{name:"recursion",n:0,bytes:0,reps:1,scenario:Scenario::Plain,thinking,tools,
                phase:Phase::Clipboard,primary:None};
            assert!(outcome(OLD,&c,s.as_bytes())==outcome(NEW,&c,s.as_bytes()),"container depth {depth}");
        }}
    }
    println!("BOUNDARY_PARITY_DONE 12");
    println!("PARITY_DONE {}",CASES.len());
}
fn main(){
    let args:Vec<_>=std::env::args().collect();
    match args.get(1).map(String::as_str){
        Some("cases")=>{
            let rows:Vec<_>=CASES.iter().map(|c|json!({"name":c.name,"n":c.n,"bytes":c.bytes,"reps":c.reps,
                "scenario":format!("{:?}",c.scenario),"thinking":c.thinking,"tools":c.tools,
                "phase":format!("{:?}",c.phase),"primary":c.primary})).collect();
            println!("{}",json!(rows));
        }
        Some("parity")=>parity(),
        Some(kind @ ("bench"|"memory"))=>{
            assert_eq!(args.len(),4);
            let c=CASES.iter().find(|c|c.name==args[3]).expect("case");
            let arm=match args[2].as_str(){"old"=>OLD,"new"=>NEW,_=>panic!("arm")};
            if kind=="bench"{bench(&args[2],arm,c)}else{memory(&args[2],arm,c)}
        }
        _=>panic!("cases|parity|bench|memory old|new case"),
    }
}
