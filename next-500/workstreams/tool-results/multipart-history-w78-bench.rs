use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::sync::atomic::{AtomicBool,AtomicIsize,AtomicUsize,Ordering::Relaxed};
use serde_json::{Value,json};
use w78_history::{process_module::ProcessComponentExportRef,v1::history::{Read,Stored,chunks::{self,Outgoing,Receiver}}};
struct Count;
static ON: AtomicBool=AtomicBool::new(false);
static N:AtomicUsize=AtomicUsize::new(0);
static B:AtomicUsize=AtomicUsize::new(0);
static LIVE:AtomicIsize=AtomicIsize::new(0);
static PEAK:AtomicIsize=AtomicIsize::new(0);
fn add(n:usize){ if ON.load(Relaxed) {N.fetch_add(1,Relaxed); B.fetch_add(n,Relaxed);
    let l=LIVE.fetch_add(n as isize,Relaxed)+n as isize; PEAK.fetch_max(l,Relaxed);}}
fn sub(n:usize){if ON.load(Relaxed){LIVE.fetch_sub(n as isize,Relaxed);}}
unsafe impl GlobalAlloc for Count {
    unsafe fn alloc(&self,l:Layout)->*mut u8 {let p=unsafe{System.alloc(l)}; if !p.is_null(){add(l.size());} p}
    unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8 {let p=unsafe{System.alloc_zeroed(l)}; if !p.is_null(){add(l.size());} p}
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {let q=unsafe{System.realloc(p,l,n)}; if !q.is_null(){sub(l.size()); add(n);} q}
    unsafe fn dealloc(&self,p:*mut u8,l:Layout){sub(l.size());unsafe{System.dealloc(p,l)};}
}
#[global_allocator] static ALLOC:Count=Count;
fn session(n:usize,session:&str, turn:u8, op:&str)->Value{
    let text="Строка \"вложение\"\n🧪";let content=text.repeat(52);
    let rows=(0..n).map(|k|json!({"id":format!("{session}-{k}"),"role":if k%2==0{"assistant"}else{"user"},"content":[{"type":"text","text":content},{"type":"metadata","entries":[{"a":[1,2,3],"b":{"tag":"value","values":["одно","два"]}}]}],"status":{"done":true,"turn":if k+1==n {turn}else{0}}})).collect::<Vec<_>>();
    if op=="resume" {json!({"state":{"conversation":{"messages":rows},"timestamp":42}})} else {json!({"state":{"messages":rows,"timestamp":42}})}
}
fn measure_receiver(wires:&[Vec<u8>])->(Value,usize,usize,isize,u128){
    let mut result=None; let mut recv=Receiver::default(); let (mut allocs,mut bytes,mut peak,mut nanos)=(0,0,0,0);
    for line in wires {
        let frame=serde_json::from_slice::<Value>(line).unwrap();
        N.store(0,Relaxed); B.store(0,Relaxed); LIVE.store(0,Relaxed);PEAK.store(0,Relaxed);
        let t=std::time::Instant::now(); ON.store(true,Relaxed);
        let decoded=black_box(recv.receive(black_box(frame))).unwrap();
        ON.store(false,Relaxed); nanos+=t.elapsed().as_nanos();
        allocs+=N.load(Relaxed);bytes+=B.load(Relaxed);peak=peak.max(PEAK.load(Relaxed));
        if decoded.is_some(){assert!(result.is_none());result=decoded;}
    }
    recv.finish().unwrap();
    (result.unwrap(),allocs,bytes,peak,nanos)
}
fn main(){
    let exp=ProcessComponentExportRef{slot:"session_storage".into(),module_id:"storage/session-storage".into()};
    let mut cache_host:Option<Stored>=None;let mut cache_worker:Option<Stored>=None;
    let cases=[
        ("legacy-one-frame","alpha",2600,0,"resume",false,false),
        ("negotiated-seed","alpha",6500,0,"resume",true,true),
        ("following-turn","alpha",6500,1,"read_committed_turn",true,true),
        ("different-session","bravo",6500,0,"resume",true,true),
        ("return-to-original","alpha",6500,2,"resume",true,true),
        ("large-no-base","alpha",18500,3,"resume",true,true),
    ];
    for (i,(label,s,n,t,op,delta,multi)) in cases.into_iter().enumerate(){
        let id=format!("h:42:{}",i+1);
        let expected=session(n,s,t,op);
        let mut encoded=expected.clone();
        let mut params=json!({"operation":op,"lease":{"session":s}});
        let read_host=delta.then(||Read::negotiate(cache_host.as_ref(),&exp,"execute",&mut params,true).unwrap());
        let read_worker=delta.then(||Read::negotiate(cache_worker.as_ref(),&exp,"execute",&mut params,false).unwrap());
        if let Some(reader)=&read_worker {
            if let Some(next)=reader.send(&id,&mut encoded) {cache_worker=Some(next);}
        }
        let array=encoded.pointer(if op=="resume"{"/state/conversation/messages"}else{"/state/messages"}).unwrap();
        let mode=if array.get("history_base").is_some(){"delta"}else if array.get("history_seed").is_some(){"seed"}else{"plain"};
        let packet=json!({"jsonrpc":"2.0","id":id,"result":encoded});
        let parts=if multi {match chunks::split(packet,8*1024*1024).unwrap(){Outgoing::Single(x)=>vec![x],Outgoing::Batch(xs)=>xs}}else{vec![packet]};
        let wires=parts.iter().map(|p|{let mut b=serde_json::to_vec(p).unwrap();b.push(b'\n');assert!(b.len()<=8*1024*1024);b}).collect::<Vec<_>>();
        drop(parts);
        let wire_bytes=wires.iter().map(Vec::len).sum::<usize>();let mut decoded=Vec::new();
        for _ in 0..3 {
            let (mut receipt,alloc_count,alloc_bytes,peak,nanos)=measure_receiver(&wires);
            let mut result=receipt["result"].take();
            if let Some(reader)=&read_host {
                if let Some(next)=reader.receive(&id,&mut result).unwrap(){cache_host=Some(next);}
            }
            assert_eq!(result,expected);
            decoded.push((alloc_count,alloc_bytes,peak,nanos));
        }
        decoded.sort_unstable_by_key(|x|x.3);
        let (alloc_count,alloc_bytes,peak,nanos)=decoded[1];
        println!("{label} {mode} {} {wire_bytes} {alloc_count} {alloc_bytes} {peak} {nanos}",wires.len());
    }
}
