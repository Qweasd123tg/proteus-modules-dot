use std::{collections::HashMap,sync::{Arc,Weak},rc::Rc,path::PathBuf,hint::black_box};
use proteus_contracts::app_protocol::{AppTranscriptTool,AppTranscriptSubagent,AppTurnMetrics};
use proteus_contracts::domain::{MessageId,ImageRef};
use gpui_shared_string::SharedString;
include!("entry.rs");
#[derive(Clone)]
struct Key{connection:u64,dir:PathBuf,id:String,edge:u32}
#[derive(Clone)]
enum Stored{Ready(Weak<()>),Waiting, Loading,Failed(SharedString)}
#[derive(Clone)]
struct Slot {key:Rc<Key>,ticket:u64,owner:Arc<()>,rearm_on_failure:bool,state:Stored,row_key:u64}
#[derive(Clone)]
struct OldSlot {key:Rc<Key>,ticket:u64,owner:Arc<()>,rearm_on_failure:bool,state:Stored}
impl From<Slot> for OldSlot {
 fn from(s:Slot)->Self{Self{key:s.key,ticket:s.ticket,owner:s.owner,rearm_on_failure:s.rearm_on_failure,state:s.state}}
}
include!("helper.rs");
fn reference(id:&str)->ImageRef{ImageRef{id:id.into(),name:"fixture.png".into(),mime_type:"image/png".into(),path:"fixture.png".into()}}
fn entry(key:u64)->Entry{Entry{key,message_id:None,role:Role::User,text:"line".into(),images:vec![],tool:None,subagent:None,turn_metrics:None,streaming:false,time:None}}
fn slot(id:&str,row_key:u64)->Slot{Slot{key:Rc::new(Key{connection:1,dir:"session".into(),id:id.into(),edge:96}),ticket:8,owner:Arc::new(()),rearm_on_failure:false,state:Stored::Waiting,row_key}}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn verify(){
 let mut state=12345u64;
 let mut random=|max:u64|{state^=state<<13;state^=state>>7;state^=state<<17;state%max};
 for _ in 0..1000{
  let n=1024+random(32) as usize;let mut rows=(0..n).map(|i|entry(i as u64)).collect::<Vec<_>>();
  let mut slots=HashMap::new();for j in 0..32{let id=format!("image{j}");let witness=random(n as u64);slots.insert(id.clone(),slot(&id,witness));if random(5)>0{rows[random(n as u64)as usize].images.push(reference(&id));if random(2)==1{rows[random(n as u64)as usize].images.push(reference(&id));}}}
  let positions=rows.iter().enumerate().map(|(i,row)|(row.key,i)).collect();
  let mut old=slots.clone();let mut new=slots;
  let a=old_retain(&mut old,&rows);let b=new_retain(&mut new,&rows,&positions);
  assert_eq!(a,b);assert_eq!(old.len(),new.len());for (id,s) in &new{assert!(Arc::ptr_eq(&s.owner,&old[id].owner));}
  let ptrs=new.values().map(|s|Arc::downgrade(&s.owner)).collect::<Vec<_>>();drop(old);
  assert!(!new_retain(&mut new,&rows,&positions));assert_eq!(ptrs.iter().filter(|p|p.upgrade().is_some()).count(),new.len());
 }
}
fn main(){
 let a=std::env::args().collect::<Vec<_>>();if a[1]=="test"{verify();println!("1000 random owner-set + witness repair cases passed");return}
 let n:usize=a[2].parse().unwrap();let count:usize=a[3].parse().unwrap();let kind=a[4].as_str();
 let mut rows:Vec<Entry>=(0..n).map(|i|entry(i as u64)).collect();let mut slots=HashMap::new();
 for j in 0..count{let id=format!("image{j}");let ix=if kind=="head"{j.min(n-1)}else if kind=="dense"{j*n/count}else{n-1-j.min(n-1)};rows[ix].images.push(reference(&id));slots.insert(id.clone(),slot(&id,if kind=="stale"{((ix+1)%n)as u64}else{ix as u64}));}
 let positions=rows.iter().enumerate().map(|(i,row)|(row.key,i)).collect();
 if kind=="retained-capacity" {slots.reserve(n*8);}
 if a[1]=="old"{
 let capacity=slots.capacity();let mut old=HashMap::with_capacity(capacity);old.extend(slots.into_iter().map(|(key,slot)|(key,OldSlot::from(slot))));
 bench(&a[1],n,count,kind,rows,positions,old,|by,rows,_|old_retain(by,rows));
 }else{bench(&a[1],n,count,kind,rows,positions,slots,new_retain);}
}
fn bench<S:Clone>(mode:&str,n:usize,count:usize,kind:&str,mut rows:Vec<Entry>,positions:HashMap<u64,usize>,mut slots:HashMap<String,S>,call:impl Fn(&mut HashMap<String,S>,&[Entry],&HashMap<u64,usize>)->bool) {
 let mut first=Vec::with_capacity(50);
 for _ in 0..50 {let mut local=slots.clone();let t=cpu();let changed=call(&mut local,&rows,&positions);assert!(!changed);first.push(cpu()-t);}
 first.sort_unstable();println!("first_us{:.3}",first[25]as f64/1000.);
 let iters=1000usize.max(5_000_000/(n+1)).min(40000);
 let t=cpu();
 for _ in 0..iters{assert!(!call(black_box(&mut slots),black_box(&rows),black_box(&positions)));}
 println!("{} n{} slots{} {} entry{} slot{} iterations{} avg_us{:.4}",mode,n,count,kind,std::mem::size_of::<Entry>(),std::mem::size_of::<S>(),iters,(cpu()-t)as f64/1000./iters as f64);
 // Force actual missing ID each time, outside timing recreate map to avoid deletion from previous iteration.
 if count>0{let missing=format!("image{}",count-1);rows.iter_mut().for_each(|r|r.images.retain(|img|img.id!=missing));let mut durations=Vec::with_capacity(30);
 for _ in 0..30{let mut local=slots.clone();let t=cpu();let changed=call(&mut local,&rows,&positions);durations.push(cpu()-t);assert!(changed&&!local.contains_key(&missing));}
 durations.sort_unstable();println!("missing_us{:.3}",durations[15]as f64/1000.);}
}
