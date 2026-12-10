#!/usr/bin/env python3
"""Exact pinned ACP projection, error mapping and contracts. No server, external editor, tools or network."""
import json,pathlib,tempfile,subprocess,shutil,sys,os
repo,patch,artifacts,rustc=map(os.path.abspath,sys.argv[1:])
P=pathlib.Path;pin='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41';acp=P('crates/proteus-core/src/app_server/acp')
def src(p):return subprocess.check_output(['git','-C',repo,'show',pin+':'+str(p)],text=True)
def section(s,a,b):i=s.index(a);return s[i:s.index(b,i)]
libs={v['target']['name']:p for v in map(json.loads,open(artifacts)) if v.get('reason')=='compiler-artifact' for p in v['filenames'] if p.endswith('.rlib')}
api=r"""
pub(crate) struct Probe(projection::Projection);
impl Probe{
 pub(crate) fn new(s:SessionId)->Self{Self(projection::Projection::new(s))}
 pub(crate) fn push(&mut self,e:EventEnvelope,fail:bool)->(Vec<serde_json::Value>,Option<String>){
  let mut v=Vec::new();let r=self.0.event(e,|x|{v.push(serde_json::to_value(&x).unwrap());
  if fail {return Err(internal("test notification sink"));}Ok(())});
  (v,r.err().map(|e|format!("{e:?}")))
 }
 pub(crate) fn fallback(&self,val:&str)->Option<serde_json::Value>{self.0.fallback_output(val.into()).map(|u|serde_json::to_value(u).unwrap())}
 #[inline(never)] pub(crate) fn timed(&self,val:String)->bool{self.0.fallback_output(val).is_some()}
}
"""
driver=r"""
#![allow(dead_code,unused_imports)]
mod domain {pub use proteus_contracts::domain::*;}
mod before;mod after;use domain::*;use std::{time::Instant,hint::black_box};
fn start(s:SessionId,t:ThreadId)->EventEnvelope{EventEnvelope::new(EventContext::new(s,t,None),0,Event::TurnStarted{session_id:s,thread_id:t,turn_id:new_turn_id()})}
fn ev(k:u32,id:MessageId,id2:MessageId,s:SessionId,t:ThreadId)->EventEnvelope{
 let e=match k{
 0|1|2|3=>Event::AssistantTextDelta{message_id:id,phase:None,offset:if k>=2{2}else{0},text:match k{0=>"",1=>"é",2=>"界",_=>"X"}.into()},
 4|5|6=>Event::AssistantMessageCompleted{message_id:id,phase:None,text:match k{4=>"",5=>"é",_=>"é界"}.into()},
 7|8=>Event::AssistantReasoningTextDelta{message_id:id,offset:0,text:if k==7 { "мысль" } else {""}.into()},
 9=>Event::AssistantReasoningMessageCompleted{message_id:id,text:"мысль".into()},
 10=>Event::AssistantMessageCompleted{message_id:id2,phase:None,text:"alternate".into()},
 11|12=>Event::AssistantMessageCompleted{message_id:id,phase:None,text:"ignored".into()},
 13=>Event::AssistantReasoningDelta{text:"just reasoning".into()},
 _=>unreachable!()};
 EventEnvelope::new(EventContext::new(if k==11{new_session_id()}else{s},if k==12{new_thread_id()}else{t},None),0,e)
}
fn parity(){let session=new_session_id();let t=new_thread_id();let a=new_message_id();let b=new_message_id();
 let first=start(session,t);let es=(0..14).map(|k|ev(k,a,b,session,t)).collect::<Vec<_>>();
 let mut counts=0;
 for n in 0..14u32.pow(4){let mut before=before::acp::Probe::new(session);let mut after=after::acp::Probe::new(session);
   assert_eq!(before.push(first.clone(),false),after.push(first.clone(),false));let mut x=n;
   for i in 0..4{let k=(x%14) as usize;x/=14;let fail=(n%7==5)&&(i==1);
    assert_eq!(before.push(es[k].clone(),fail),after.push(es[k].clone(),fail));
    for val in ["","итог"]{let old=before.fallback(val);let new=after.fallback(val);assert_eq!(old,new,"{n} {i} {val}");counts+=1}
   }
 }
 println!("event traces={} states={} fallback outcomes={} (wire updates and errors also compared)",14u32.pow(4),14u32.pow(4)*4,counts);
}
#[test] fn traces(){parity();}
fn main(){parity();let s=new_session_id();let t=new_thread_id();
 for n in [0,1,16,128,4096]{for has in [false,true]{
 let mut old=before::acp::Probe::new(s);let mut new=after::acp::Probe::new(s);let st=start(s,t);old.push(st.clone(),false);new.push(st,false);
 for i in 0..n{let e=EventEnvelope::new(EventContext::new(s,t,None),0,Event::AssistantMessageCompleted{message_id:new_message_id(),phase:None,text:if i+1==n && has{"shown".into()}else{String::new()}});old.push(e.clone(),false);new.push(e,false);}
 let reps:usize=(1_000_000/n.max(1)).clamp(1000,100000);let mut va=vec![];let mut vb=vec![];
 let run=|which:bool|{let origin=Instant::now();for _ in 0..reps{let input=black_box(String::new());let r=if which{black_box(&new).timed(input)}else{black_box(&old).timed(input)};assert!(!black_box(r));}origin.elapsed().as_nanos() as f64/reps as f64};
 for i in 0..11{if i%2==0{va.push(run(false));vb.push(run(true));}else{vb.push(run(true));va.push(run(false));}}
 va.sort_by(f64::total_cmp);vb.sort_by(f64::total_cmp);println!("tracked={n} one_nonempty={has} fallback ns {:.1} -> {:.1}",va[5],vb[5]);
 }}
}
"""
with tempfile.TemporaryDirectory() as td:
 d=P(td)
 for tag in ['before','after']:
    v=d/tag;v.mkdir();raw=v/acp;raw.mkdir(parents=True)
    for n in ['projection','tests']:(raw/(n+'.rs')).write_text(src(acp/(n+'.rs')))
    if tag=='after':subprocess.run(['git','apply',patch],cwd=v,check=True)
    dst=v/'acp';dst.mkdir()
    shutil.copy(raw/'projection.rs',dst/'projection.rs')
    (dst/'tool_updates.rs').write_text(src(acp/'tool_updates.rs'))
    (v/'text_delta.rs').write_text(src(acp.parent/'text_delta.rs'))
    (v/'mod.rs').write_text('mod text_delta; pub(super) mod acp;')
    tests=(raw/'tests.rs').read_text()
    case='#[test]\nfn canonical_completion_does_not_repeat_streamed_unicode_or_peer_text'
    case2='#[test]\nfn readable_reasoning_uses_thought_chunks_without_duplicate_completion_or_answer_state';end='\n#[test]\n'
    selected=section(tests,case,case2)+section(tests,case2,end)
    internal=section(src(acp/'mod.rs'),'fn internal(error:', '#[cfg(test)]')
    (v/'acp.rs').write_text('use crate::domain::*;use agent_client_protocol::Error;mod projection;mod tool_updates;\n'+internal+'\n'+api+'\n#[cfg(test)] mod tests {use super::*;\n'+selected+'\n}')
 (d/'driver.rs').write_text(driver)
 cmd=[rustc,'--edition=2024','-O','-Awarnings','-L','dependency='+str(P(libs['serde_json']).parent)]
 for name in ['serde_json','proteus_contracts','agent_client_protocol']:cmd+=['--extern',name+'='+libs[name]]
 for mode in ['test','run']:
    subprocess.run(cmd+(['--test'] if mode=='test' else [])+['driver.rs','-o',mode],cwd=d,check=True)
    subprocess.run([str(d/mode)]+(['--test-threads=1'] if mode=='test' else []),cwd=d,check=True)
