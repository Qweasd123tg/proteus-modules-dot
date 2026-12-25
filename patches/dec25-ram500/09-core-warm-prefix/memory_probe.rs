use super::*;
use std::{alloc::{GlobalAlloc, Layout, System}, sync::atomic::{AtomicUsize, Ordering::Relaxed}, time::Instant};
use proteus_contracts::{contracts::ProcessModelInput, model_standard::{CanonicalMessage, CanonicalModelRequest, ContentPart, MessageRole}, domain::{ModelRef,ToolCall,ToolResult}};

// Lab-only allocator census; counts requested live allocation bytes, not RSS/PSS.
struct Counter;
static LIVE: AtomicUsize=AtomicUsize::new(0);
static PEAK: AtomicUsize=AtomicUsize::new(0);
fn add(n:usize) { let live=LIVE.fetch_add(n,Relaxed)+n; PEAK.fetch_max(live,Relaxed); }
unsafe impl GlobalAlloc for Counter {
  unsafe fn alloc(&self,l:Layout)->*mut u8{ let p=unsafe {System.alloc(l)}; if !p.is_null(){add(l.size());} p}
  unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe {System.dealloc(p,l)};LIVE.fetch_sub(l.size(),Relaxed);}
  unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc_zeroed(l)};if !p.is_null(){add(l.size());}p}
  unsafe fn realloc(&self,p:*mut u8,l:Layout,new:usize)->*mut u8{let q=unsafe{System.realloc(p,l,new)};if !q.is_null(){if new>l.size(){add(new-l.size());}else{LIVE.fetch_sub(l.size()-new,Relaxed);}}q}
}
#[global_allocator]
static ALLOCATOR:Counter=Counter;

#[test]
#[ignore]
fn ram500_delta_phase_probe(){
    let pairs:usize=std::env::var("PROTEUS_PAIRS").unwrap_or_else(|_|"4000".into()).parse().unwrap();
    let mode=std::env::var("PROTEUS_FIXTURE").unwrap_or_else(|_|"warm".into());
    let target=Export::new("model","fixture");
    let scope=Some(Scope::new().unwrap());
    let init=(0..pairs).flat_map(|i|{
      let id=format!("call-{i}");
      [CanonicalMessage::new(MessageRole::Assistant,vec![ContentPart::ToolCall{call:ToolCall::new(id.clone(),"read_file",json!({"path":format!("src/{i}.rs")}))}]),
       CanonicalMessage::new(MessageRole::Tool,vec![ContentPart::ToolResult{result:ToolResult::ok(id,"x".repeat(128))}])]
    }).collect::<Vec<_>>();
    let input=|rows| ProcessModelInput{request:CanonicalModelRequest::new(ModelRef::new("local","fixture"),rows),stream:true};
    let mut seed=serde_json::to_value(input(init.clone())).unwrap();
    let sent=Base::send_scoped(scope,None,"seed",&target,"stream",&mut seed);
    drop(seed);
    let hint=ModelHistoryHint::default();
    if let Some(ref s)=sent && mode!="cold" {hint.observe(s);}
    let previous=if mode=="cold"{None}else{sent.as_ref()};
    let mut source=init;
    if mode=="late" {
      let last=source.len()-1;
      source[last].parts[0].payload = ContentPart::ToolResult{result:ToolResult::ok("changed".into(),"y".repeat(128))};
    }
    source.push(CanonicalMessage::text(MessageRole::User,"ok"));
    let mut expected=None;
    for trial in 0..12 {
      let v=if matches!(trial%4,1|2){"B"}else{"A"};
      let mut inp=input(source.clone());
      let before=LIVE.load(Relaxed);
      PEAK.store(before,Relaxed);
      let t=Instant::now();
      let mut wire;
      let next;
      if v=="B" {
        let rows=std::mem::take(&mut inp.request.messages);
        wire=serde_json::to_value(inp).unwrap();
        let st=hint.prepare(&mut wire,rows,|r|!r.parts.is_cold()).unwrap();
        let (_,p)=st.resolve(previous,"next",&target,&mut wire).unwrap();
        next=p.map(|(_,b)|b).or_else(|| Base::send_scoped(scope,previous,"next",&target,"stream",&mut wire));
      }else {
        wire=serde_json::to_value(inp).unwrap();
        next=Base::send_scoped(scope,previous,"next",&target,"stream",&mut wire);
      }
      std::hint::black_box(&next); std::hint::black_box(&wire);
      let micros=t.elapsed().as_micros();
      let peak=PEAK.load(Relaxed).saturating_sub(before);
      let encoded=serde_json::to_vec(&wire).unwrap();
      if let Some(ref expected)=expected {assert_eq!(encoded,*expected);}else{expected=Some(encoded);}
      println!("DELTA_SAMPLE {pairs} {mode} {trial} {v} {peak} {micros}");
    }
}
