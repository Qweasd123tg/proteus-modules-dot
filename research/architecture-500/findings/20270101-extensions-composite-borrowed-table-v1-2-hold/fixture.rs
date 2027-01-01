#![allow(dead_code,unused_imports,unexpected_cfgs)]
mod encoded_byte_budget;
mod old;
mod new;
include!("writer.rs");

use proteus_extension::{Content,Value,json};
use std::{hint::black_box,io::{self,Write},sync::Arc,time::Instant};

#[derive(Default)]
struct CountSink{bytes:usize}
impl Write for CountSink {
 fn write(&mut self,b:&[u8])->io::Result<usize>{self.bytes+=black_box(b).len();Ok(b.len())}
 fn flush(&mut self)->io::Result<()>{Ok(())}
}
#[cfg(count_alloc)]
mod alloc {
 use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicI64,Ordering::Relaxed}};
 static LIVE:AtomicI64=AtomicI64::new(0);
 static PEAK:AtomicI64=AtomicI64::new(0);
 static CALLS:AtomicI64=AtomicI64::new(0);
 fn add(n:i64){let live=LIVE.fetch_add(n,Relaxed)+n;PEAK.fetch_max(live,Relaxed);}
 struct Counter;
 // Fixture-only instrumentation of requested allocator bytes, not product code.
 unsafe impl GlobalAlloc for Counter {
  unsafe fn alloc(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc(l)};if !p.is_null(){CALLS.fetch_add(1,Relaxed);add(l.size() as i64);}p}
  unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8{let p=unsafe{System.alloc_zeroed(l)};if !p.is_null(){CALLS.fetch_add(1,Relaxed);add(l.size() as i64);}p}
  unsafe fn dealloc(&self,p:*mut u8,l:Layout){add(-(l.size() as i64));unsafe{System.dealloc(p,l)}}
  unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{let q=unsafe{System.realloc(p,l,n)};if !q.is_null(){CALLS.fetch_add(1,Relaxed);add(n as i64-l.size() as i64);}q}
 }
 #[global_allocator]static GLOBAL:Counter=Counter;
 pub fn live()->i64{LIVE.load(Relaxed)}
 pub fn begin()->(i64,i64){let live=live();PEAK.store(live,Relaxed);(live,CALLS.load(Relaxed))}
 pub fn report(b:(i64,i64))->(i64,i64,i64){(live()-b.0,PEAK.load(Relaxed)-b.0,CALLS.load(Relaxed)-b.1)}
}
fn cpu_ns()->u64 {
 let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
 t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64
}
const SOURCE_CAP:usize=256*1024;
const MEMO_CAP:usize=16*1024;
fn input(source:String)->Arc<Content>{
 Arc::new(Content{language:"json-render".into(),source,context:Value::Null,source_revision:Some(7)})
}
fn text(s:impl Into<String>)->Value{json!({"type":"text","text":s.into()})}
fn table(n:usize,style:&str,order:&str)->Value{
 let rows:Vec<_>=(0..n).map(|i|[
   format!("file-{i:05}.rs"),
   match style {
    "plain"=>format!("result-{i:05}-ok"),
    "escaped"=>format!("line {i:05}\n\"path\"\\"),
    "unicode"=>format!("雪 é résultat {i:05}"),
    _=>panic!("style {style}")
   }
 ]).collect();
 match order {
  "columns"=>json!({"type":"table","columns":["Name","Details"],"filterable":true,"rows":rows}),
  "rows"=>json!({"type":"table","rows":rows,"filterable":true,"columns":["Name","Details"]}),
  "late-type"=>json!({"rows":rows,"columns":["Name","Details"],"filterable":true,"type":"table"}),
  _=>panic!("order {order}")
 }
}
fn card(children:Vec<Value>)->Value{json!({"type":"card","title":null,"children":children})}
fn report(t:Value)->Value{card(vec![text("Before"),t,json!({"type":"metric","label":"Total","value":"12"})])}
fn pad(mut s:String,len:usize)->String {assert!(s.len()<=len);s.extend(std::iter::repeat_n(' ',len-s.len()));s}
fn prepare(name:&str,n:usize)->(Arc<Content>,bool){
 let plain=||table(n,"plain","columns");
 let mut valid=true;
 let source=match name {
  "card"=>report(plain()).to_string(),
  "stack"=>json!({"type":"stack","gap":"medium","children":[text("Before"),table(n,"plain","rows"),text("After")]}).to_string(),
  "escaped"=>report(table(n,"escaped","rows")).to_string(),
  "unicode"=>report(table(n,"unicode","columns")).to_string(),
  "two-tables"=>card(vec![plain(),table(n,"escaped","rows"),json!({"type":"tabs","tabs":[{"label":"Details","children":[text("Nested")]}]})]).to_string(),
  "direct"=>plain().to_string(),
  "direct-rows"=>table(n,"plain","rows").to_string(),
  "named"=>{let mut t=plain();t.as_object_mut().unwrap().shift_remove("type");json!({"root":"table-a","elements":{"table-a":{"type":"Table","props":t}}}).to_string()},
  "tiny"=>text("Hello").to_string(),
  "empty-card"=>card(vec![]).to_string(),
  "no-table-text"=>card(vec![text("x".repeat(n*32))]).to_string(),
  "no-table-many"=>{assert!(n<=1999);card((0..n).map(|i|text(format!("description-{i:05}-{}", "x".repeat(20)))).collect()).to_string()},
  "hint-early"=>json!({"type":"card","title":"table","children":[text("x".repeat(n*32)),text("After")]}).to_string(),
  "hint-late"=>card(vec![text("x".repeat(n*32)),text("table")]).to_string(),
  "nested-card"=>card(vec![json!({"type":"stack","children":[plain()]}),text("After")]).to_string(),
  "nested-tabs"=>card(vec![json!({"type":"tabs","tabs":[{"label":"Report","children":[plain()]}]})]).to_string(),
  "tabs-root"=>json!({"type":"tabs","tabs":[{"label":"Report","children":[plain()]}]}).to_string(),
  "late-root"=>json!({"title":null,"children":[plain(),text("After")],"type":"card"}).to_string(),
  "late-child"=>report(table(n,"plain","late-type")).to_string(),
  "direct-late-type"=>table(n,"plain","late-type").to_string(),
  "threshold-equal"=>pad(report(plain()).to_string(),MEMO_CAP),
  "threshold-plus"=>pad(report(plain()).to_string(),MEMO_CAP+1),
  "cap-equal"=>pad(report(plain()).to_string(),SOURCE_CAP),
  "cap-plus"=>{valid=false;pad(report(plain()).to_string(),SOURCE_CAP+1)},
  "duplicate-root"=>report(plain()).to_string().replacen("\"type\":\"card\"","\"type\":\"stack\",\"type\":\"card\"",1),
  "duplicate-table"=>report(plain()).to_string().replacen("\"filterable\":true","\"filterable\":true,\"filterable\":false",1),
  "duplicate-sibling"=>report(plain()).to_string().replacen("\"text\":\"Before\"","\"text\":\"Old\",\"text\":\"Before\"",1),
  "ragged-late"=>{valid=false;let mut t=plain();t["rows"].as_array_mut().unwrap().last_mut().unwrap().as_array_mut().unwrap().pop();report(t).to_string()},
  "bad-filter"=>{valid=false;let mut t=plain();t["filterable"]=json!(null);report(t).to_string()},
  "bad-sibling"=>{valid=false;card(vec![plain(),json!({"type":"text","text":"After","unknown":true})]).to_string()},
  "nonobject"=>{valid=false;card(vec![plain(),Value::Bool(true)]).to_string()},
  "trailing"=>{valid=false;let mut s=report(plain()).to_string();s.push('x');s},
  "truncated"=>{valid=false;let mut s=report(plain()).to_string();s.pop();s},
  "depth24"|"depth25"=>{let mut v=text("Leaf");let count=if name=="depth24"{23}else{valid=false;24};for _ in 0..count{v=json!({"type":"stack","children":[v]});}card(vec![plain(),v]).to_string()},
  "nodes2000"|"nodes2001"=>{let count=if name=="nodes2000"{1998}else{valid=false;1999};let mut v=vec![plain()];v.extend((0..count).map(|_|text("x")));card(v).to_string()},
  "direct-ragged"=>{valid=false;let mut t=plain();t["rows"].as_array_mut().unwrap().last_mut().unwrap().as_array_mut().unwrap().pop();t.to_string()},
  _=>panic!("unknown case {name}")
 };
 assert!(source.len()<=SOURCE_CAP || name=="cap-plus");
 (input(source),valid)
}
trait RenderState:Default {
 fn render<W:Write>(&mut self,view:&str,source:&Arc<Content>,filters:bool,out:&mut W)->anyhow::Result<()>;
 fn memo(&self)->bool;
 fn close(&mut self,view:&str);
}
macro_rules! state_impl {
 ($module:ident)=>{
  impl RenderState for $module::State {
   fn render<W:Write>(&mut self,view:&str,source:&Arc<Content>,filters:bool,out:&mut W)->anyhow::Result<()>{$module::State::render(self,view,source,filters,out)}
   fn memo(&self)->bool{$module::State::memo(self)}
   fn close(&mut self,view:&str){$module::State::close(self,view)}
  }
 }
}
state_impl!(old);state_impl!(new);
fn phase<S:RenderState,W:Write>(state:&mut S,source:&Arc<Content>,filters:bool,out:&mut W)->anyhow::Result<()>{
 state.render("pane",source,filters,out)
}
fn capture<S:RenderState>(state:&mut S,source:&Arc<Content>,filters:bool)->(Result<Vec<u8>,String>,bool){
 let mut wire=Vec::new();
 let result=phase(state,source,filters,&mut wire);
 let output=match result {
  Ok(())=>{assert_eq!(wire.last(),Some(&b'\n'));assert!(serde_json::from_slice::<Value>(&wire).is_ok());Ok(wire)}
  Err(e)=>{assert!(wire.is_empty());Err(format!("{e:#}"))}
 };
 assert_eq!(Arc::strong_count(source),1);
 (output,state.memo())
}
fn digest(bytes:&[u8])->u64{bytes.iter().fold(0xcbf29ce484222325_u64,|h,&b| (h^u64::from(b)).wrapping_mul(0x100000001b3))}
fn parity(source:&Arc<Content>,valid:bool,filters:bool,name:&str){
 let previous=input(report(table(4,"plain","columns")).to_string());
 let mut a=old::State::default();let mut b=new::State::default();
 let warm_a=capture(&mut a,&previous,filters);let warm_b=capture(&mut b,&previous,filters);
 assert_eq!(warm_a,warm_b);assert!(warm_a.1);
 let first=capture(&mut a,source,filters);let other=capture(&mut b,source,filters);
 assert_eq!(first,other,"{name}");
 assert_eq!(first.0.is_ok(),valid,"{name}: {:?}",first.0.as_ref().err());
 if !valid||source.source.len()>MEMO_CAP{assert!(!first.1);}
 let second=capture(&mut a,source,!filters);let third=capture(&mut b,source,!filters);
 assert_eq!(second,third,"feature flip");
 assert_eq!(capture(&mut a,&previous,filters),capture(&mut b,&previous,filters),"recovery");
 a.close("pane");b.close("pane");assert!(!a.memo()&&!b.memo());
 let da=old::direct(&source.source,filters).unwrap_or(false);
 let db=new::direct(&source.source,filters).unwrap_or(false);
 assert_eq!(da,db);
 let composite=new::composite(&source.source,filters);
 let large=source.source.len()>MEMO_CAP && source.source.len()<=SOURCE_CAP;
 if matches!(name,"card"|"stack"|"escaped"|"unicode"|"two-tables"|"threshold-plus"|"cap-equal"|"hint-early"|"hint-late"|"nested-card"|"nested-tabs"|"late-child"|"duplicate-sibling"|"depth24"|"nodes2000")&&large {assert!(composite,"{name}");}
 if matches!(name,"direct"|"direct-rows"|"named")&&large{assert!(da,"{name}");}
 if matches!(name,"no-table-text"|"no-table-many"|"late-root"|"tabs-root"|"duplicate-root"|"duplicate-table"|"depth25"|"nodes2001")||!valid {assert!(!composite,"{name}");}
 let bytes=match &first.0{Ok(v)=>v.as_slice(),Err(e)=>e.as_bytes()};
 println!("parity source={} valid={} bytes={} digest={} memo={} direct={} composite={}",source.source.len(),u8::from(valid),bytes.len(),digest(bytes),u8::from(first.1),u8::from(da),u8::from(composite));
}
fn timing<S:RenderState>(source:&Arc<Content>,valid:bool,filters:bool,reps:usize,warm:bool){
 assert!(reps>0&&reps<=100_000);
 let mut memo=S::default();
 // Warm cache and instruction pages before the measured window.
 let mut first=CountSink::default();
 assert_eq!(phase(&mut memo,source,filters,&mut first).is_ok(),valid);
 if warm{assert!(valid&&memo.memo());}else{memo=S::default();}
 let mut total=0;let mut errors=0;
 let start=Instant::now();let cpu=cpu_ns();
 for _ in 0..reps{
  let mut out=CountSink::default();
  let result=if warm{phase(&mut memo,black_box(source),black_box(filters),&mut out)}
    else{let mut cold=S::default();phase(&mut cold,black_box(source),black_box(filters),&mut out)};
  errors+=usize::from(black_box(result).is_err());total+=black_box(out.bytes);
 }
 let elapsed_cpu=cpu_ns()-cpu;let elapsed_wall=start.elapsed().as_nanos();
 assert_eq!(errors,if valid{0}else{reps});
 assert_eq!(total,first.bytes*reps);
 assert_eq!(Arc::strong_count(source),1);
 println!("cpu={} wall={} repeats={} source={} bytes={} errors={} memo={}",elapsed_cpu,elapsed_wall,reps,source.source.len(),total,errors,u8::from(memo.memo()));
}
#[cfg(count_alloc)]
fn memory<S:RenderState>(source:&Arc<Content>,valid:bool,filters:bool,mode:&str){
 let previous=input(report(table(4,"plain","columns")).to_string());
 let mut state=S::default();
 let idle=alloc::live();
 if mode=="memory-replace" {assert!(phase(&mut state,&previous,filters,&mut CountSink::default()).is_ok()&&state.memo());}
 if mode=="memory-warm" {assert!(phase(&mut state,source,filters,&mut CountSink::default()).is_ok()&&state.memo());}
 let before=alloc::begin();
 let mut out=CountSink::default();
 let result=phase(&mut state,source,filters,&mut out);
 assert_eq!(result.is_ok(),valid);drop(result);
 let after=alloc::report(before);
 let memo=state.memo();
 assert_eq!(Arc::strong_count(source),1);assert_eq!(Arc::strong_count(&previous),1);
 drop(state);let dropped=alloc::live()-idle;assert_eq!(dropped,0);
 println!("memory source={} bytes={} valid={} initial_memo={} live_delta={} peak={} requests={} memo={} dropped={}",source.source.len(),out.bytes,u8::from(valid),before.0-idle,after.0,after.1,after.2,u8::from(memo),dropped);
}
fn main(){
 let a:Vec<String>=std::env::args().collect();assert_eq!(a.len(),7);
 let (mode,version,name)=(&*a[1],&*a[2],&*a[3]);let n:usize=a[4].parse().unwrap();let filters=match &*a[5]{"0"=>false,"1"=>true,_=>panic!("filters")};let reps:usize=a[6].parse().unwrap();
 let (source,valid)=prepare(name,n);
 match mode{
 "parity"=>{assert_eq!(reps,1);parity(&source,valid,filters,name)}
 "cpu-cold"|"cpu-warm"=>{assert!(!cfg!(count_alloc));match version{"old"=>timing::<old::State>(&source,valid,filters,reps,mode=="cpu-warm"),"new"=>timing::<new::State>(&source,valid,filters,reps,mode=="cpu-warm"),_=>panic!("variant")}},
 #[cfg(count_alloc)]
 "memory"|"memory-warm"|"memory-replace"=>{assert_eq!(reps,1);match version{"old"=>memory::<old::State>(&source,valid,filters,mode),"new"=>memory::<new::State>(&source,valid,filters,mode),_=>panic!("variant")}},
 _=>panic!("mode {mode}")
 }
}
