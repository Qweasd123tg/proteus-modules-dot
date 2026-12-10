#!/usr/bin/env python3
"""verify-shaper.py CORE_GIT READY_PATCH CORE_CARGO_ARTIFACTS_JSONL [rustc]
JSONL from an exact-pin proteus-core Cargo test build contains actual contract and serde rlibs."""
import subprocess as sp, sys, tempfile,json
from pathlib import Path
root,patch,msgs=(Path(s).resolve() for s in sys.argv[1:4])
pin='c843285f2ecb83f71fc816ba6f5fc04bb5cfca85'
f='crates/proteus-contracts/src/model_standard/shaper.rs'
old=sp.check_output(['git','-C',root,'show',pin+':'+f],text=True)
k='.any(|part| matches!(part.payload, super::ContentPart::Image { .. }))'
head=r"""
use proteus_contracts::domain;
use std::{cell::Cell,hint::black_box,time::Instant};
thread_local!{static VISITS:Cell<usize>=const{Cell::new(0)};}
mod model_standard{
pub use proteus_contracts::model_standard::*;
"""
body=r"""
use domain::{CacheHints,HostedToolConfig,ImageRef,ModelRef,ResponseFormat,ToolSpec,ToolSurface,ToolSafety,WebSearchHostedToolConfig};
use model_standard::{CanonicalModelRequest,CanonicalMessage,MessageRole,ModelOperation,ModelCapabilities,ContentPart};
type Shape=fn(CanonicalModelRequest,&ModelCapabilities)->anyhow::Result<CanonicalModelRequest>;
fn req(n:usize,image:Option<usize>,compact:bool,kind:u8,schema:bool)->CanonicalModelRequest{
 let mut messages=vec![CanonicalMessage::new(MessageRole::System,vec![])];
 for g in (0..n).step_by(3){
  let parts=(g..n.min(g+3)).map(|i|if image==Some(i){
   ContentPart::Image{image:ImageRef{id:"inert-id".into(),name:"fixture.png".into(),mime_type:"image/png".into(),path:"not-opened".into()}}
  }else if i%2==1{ContentPart::ReasoningSummary{text:"mixed".into()}}else{ContentPart::Text{text:"текст".into()}}).collect();
  messages.push(CanonicalMessage::new(MessageRole::User,parts));
 }
 let mut r=CanonicalModelRequest::new(ModelRef::new("fixture","test"),messages);
 r.cache=CacheHints::new(true,true).with_routing_key("test");
 r.limits.max_input_tokens=Some(900);
 if compact{r.operation=ModelOperation::Compact}
 if schema{r.response_format=ResponseFormat::JsonSchema{name:"sample".into(),schema:serde_json::json!({"type":"string"}),strict:true}}
 if kind>0{
  let (name,surf)=if kind==1{("inert",ToolSurface::freeform_lark("start: \"ok\""))}
   else{("web_search",ToolSurface::provider_hosted(HostedToolConfig::WebSearch{config:WebSearchHostedToolConfig::default()}))};
  r.tools.push(ToolSpec::new(name,"metadata only",serde_json::json!({}),if kind==2{ToolSafety::Network}else{ToolSafety::ReadOnly}).with_surface(surf));
 }
 r
}
fn normalized(v:anyhow::Result<CanonicalModelRequest>)->Result<Vec<u8>,String>{v.map(|x|serde_json::to_vec(&x).unwrap()).map_err(|e|format!("{e:#}"))}
fn timed(f:Shape, mut request:CanonicalModelRequest,c:&ModelCapabilities,reps:usize)->(CanonicalModelRequest,u128){
 let t=Instant::now(); for _ in 0..reps {request=black_box(f)(black_box(request),black_box(c)).unwrap();}let ns=t.elapsed().as_nanos();(request,ns)
}
fn main(){
 use model_standard::{old,new,oldcount,newcount};
 let a:Shape=|r,c|old::RequestShaper.shape(r,c);let b:Shape=|r,c|new::RequestShaper.shape(r,c);
 let ac:Shape=|r,c|oldcount::RequestShaper.shape(r,c);let bc:Shape=|r,c|newcount::RequestShaper.shape(r,c);
 let mut cases=0;let mut msgs=0;
 for (n,img) in [(0,None),(7,None),(7,Some(0)),(7,Some(3)),(7,Some(6))] {
 for compact in [false,true]{for kind in 0..4 {for schema in [false,true]{
 let r=req(n,img,compact,kind,schema);
 for bits in 0..64{
 let image=bits&1!=0;let comp=bits&2!=0;let tools=bits&4!=0;let free=bits&8!=0;let json=bits&16!=0;let hosted=bits&32!=0;
 let mut caps=ModelCapabilities::empty().with_image_input(image).with_compaction(comp).with_tools(tools).with_freeform_tools(free)
 .with_json_schema(json).with_cache_hints(free).with_reasoning_config(hosted).with_max_input_tokens(Some(512));
 if hosted{caps=caps.with_provider_hosted_tools(vec![domain::HostedToolKind::WebSearch])}
 let want=if compact&&!comp{Some("model 'test' does not support native compaction")}
 else if img.is_some()&&!image{Some("model 'test' does not support image input")}
 else if tools&&kind==1&&!free{Some("model 'test' does not support freeform tools: 'inert'")}
 else if tools&&kind==3{Some("provider-hosted tool 'web_search' must use ToolSafety::Network")}
 else if tools&&kind==2&&!hosted{Some("model 'test' does not support provider-hosted tool 'web_search'")}
 else if schema&&!json{Some("model 'test' does not support JSON schema responses")}else{None};
 let old=normalized(a(r.clone(),&caps));let new=normalized(b(r.clone(),&caps));assert_eq!(old,new);
 assert_eq!(old.as_ref().err().map(String::as_str),want);if old.is_ok(){msgs+=1}
 let part_visits=if compact&&!comp{0}else{img.map(|i|i+1).unwrap_or(n)};
 for (f,visits) in [(ac,part_visits),(bc,if image{0}else{part_visits})]{VISITS.set(0);assert_eq!(normalized(f(r.clone(),&caps)),old);assert_eq!(VISITS.get(),visits)}
 cases+=1;
 }}}}}
 println!("{cases} A/B cases ({msgs} successful exact JSON bodies; remaining exact errors plus independent precedence oracle); instrumented logical visit counts confirmed");
 for image in [true,false]{let caps=ModelCapabilities::empty().with_image_input(image);
 let mut r=req(50_000,None,false,0,false);let reps=128;
 let mut x=vec![];let mut y=vec![];
 for round in 0..5{for use_new in [round%2!=0,round%2==0]{let (next,ns)=timed(if use_new{b}else{a},r,&caps,reps);r=next;
 if use_new{y.push(ns)}else{x.push(ns)}}}black_box(r);
 x.sort();y.sort();println!("{reps} uninstrumented shape calls, 50000 text/reasoning parts, supports_image_input={image}, median of 5 stock/candidate pairs: {:.3}/{:.3} ms",x[2]as f64/1e6,y[2]as f64/1e6);
 }
}
"""
with tempfile.TemporaryDirectory() as t:
 d=Path(t);path=d/f;path.parent.mkdir(parents=True);path.write_text(old);sp.run(['git','apply',patch],cwd=d,check=True);new=path.read_text()
 rs=d/'s.rs';text=head
 for name,code in [('old',old),('new',new),('oldcount',old),('newcount',new)]:
  source=code.split('#[cfg(test)]')[0]
  if name.endswith('count'):
   assert source.count(k)==1;source=source.replace(k,'.inspect(|_| crate::VISITS.set(crate::VISITS.get()+1))'+k)
  text+='pub mod '+name+'{'+source+'}'
 rs.write_text(text+'}'+body);names={'proteus_contracts','anyhow','serde_json'};libs={}
 for line in msgs.read_text().splitlines():
  j=json.loads(line);n=j.get('target',{}).get('name')
  if n in names and j.get('reason')=='compiler-artifact':libs[n]=next(f for f in j['filenames'] if f.endswith('.rlib'))
 assert libs.keys()==names
 cmd=[sys.argv[4] if len(sys.argv)>4 else 'rustc','-O','--edition=2024','-L','dependency='+str(Path(libs['proteus_contracts']).parent)]
 for n,f in libs.items():cmd+=['--extern',n+'='+f]
 sp.run(cmd+[rs,'-o',d/'s'],check=True);sp.run([d/'s'],check=True)
