#![allow(dead_code,private_bounds,private_interfaces)]
extern crate self as gpui_kit;
pub use ui::harness::{App,WeakEntity};
mod ui { pub mod harness {
use std::{alloc::{GlobalAlloc,Layout,System},cell::{Cell,RefCell},marker::PhantomData,ops::{Deref,DerefMut},rc::{Rc,Weak}};
use serde_json::{Value,json};
use sha2::{Digest,Sha256};
pub struct Counting;
thread_local!{static ALLOCS:Cell<Option<usize>>=const{Cell::new(None)};}
unsafe impl GlobalAlloc for Counting {
 unsafe fn alloc(&self, l:Layout)->*mut u8{
  let _=ALLOCS.try_with(|s| {if let Some(n)=s.get(){s.set(Some(n+1));}});
  unsafe{System.alloc(l)}
 }
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
#[global_allocator] static GLOBAL:Counting=Counting;
fn count<T>(f:impl FnOnce()->T)->(T,usize) {
 ALLOCS.with(|s|s.set(Some(0)));
 let value=f();
 (value,ALLOCS.with(|s|s.take().unwrap()))
}
type Log=Rc<RefCell<Vec<Value>>>;
#[derive(Clone,Default)] pub struct App{log:Log}
pub struct WeakEntity<T>(Weak<RefCell<T>>);
impl<T> Clone for WeakEntity<T>{fn clone(&self)->Self{Self(self.0.clone())}}
impl<T> WeakEntity<T> {
 pub fn new_invalid()->Self{Self(Weak::new())}
 pub fn update<R>(&self,cx:&mut App,f:impl FnOnce(&mut T,&mut Context<T>)->R)->Result<R,&'static str>{
  let owner=self.0.upgrade().ok_or("entity released")?;
  let mut entity=owner.borrow_mut();
  let mut new=Context{app:cx.clone(),owner:self.clone()};
  Ok(f(&mut entity,&mut new))
 }
}
pub struct Context<T>{app:App,owner:WeakEntity<T>}
impl<T> Deref for Context<T>{type Target=App;fn deref(&self)->&App{&self.app}}
impl<T> DerefMut for Context<T>{fn deref_mut(&mut self)->&mut App{&mut self.app}}
impl<T> Context<T>{
 fn weak_entity(&self)->WeakEntity<T>{self.owner.clone()}
 fn emit(&mut self,_:WillResize){self.log.borrow_mut().push(json!("will resize"));}
 fn notify(&mut self){self.log.borrow_mut().push(json!("notify"));}
}
#[allow(unused_imports)] mod view {pub(super) use super::DeclarativeView;}
mod widget_action {include!("widget_action.rs");}
use widget_action::WidgetAction;
struct WillResize;
struct Runtime{log:Log,closed:Rc<Cell<bool>>}
impl Runtime{
 fn read(&self,_:&App)->&Self{self}
 fn send_action(&self,action:&Outgoing)->Result<(),&'static str>{
  self.log.borrow_mut().push(json!(["attempt",action,self.closed.get()]));
  if self.closed.get(){Err("fixture sender closed")}else{Ok(())}
 }
}
pub(super) struct DeclarativeView {
 action_sequence:u64,view:String,runtime:Runtime,action_failure:Option<String>,resize_on_reply:bool,
}
#[derive(Default,Clone,Copy)] struct Bounds<P>(PhantomData<P>);
type Pixels=f32;
struct MouseUpEvent;
struct Window;
include!("source.rs");
fn new_view(id:&str,cx:&App,blocked:Rc<Cell<bool>>)->Rc<RefCell<DeclarativeView>>{
 Rc::new(RefCell::new(DeclarativeView{action_sequence:7,view:id.into(),runtime:Runtime{log:cx.log.clone(),closed:blocked},action_failure:None,resize_on_reply:false}))
}
fn context<T>(e:&Rc<RefCell<T>>,cx:&App)->Context<T>{Context{app:cx.clone(),owner:WeakEntity(Rc::downgrade(e))}}
fn action(e:&Rc<RefCell<DeclarativeView>>,cx:&App,name:&str)->WidgetAction{
 let mut c=context(e,cx);
 e.borrow().test_action(name,&mut c)
}
fn state(view:&Rc<RefCell<DeclarativeView>>)->Value {
 let v=view.borrow();json!([v.action_sequence,v.action_failure,v.resize_on_reply])
}
#[cfg_attr(test,test)]
fn released_view_is_not_kept_alive_or_retargeted(){
 let mut cx=App::default();
 let blocked=Rc::new(Cell::new(false));
 let original=new_view("same", &cx,blocked.clone());
 let mut sink=action(&original,&cx,"select");
 let watch=Rc::downgrade(&original);
 assert!(sink.rebind("next"));
 assert!(!sink.rebind("next"));
 sink.row("строка", "open", &mut cx);
 assert_eq!(*cx.log.borrow(),vec![
   json!(["attempt",{"type":"action","sequence":8,"view":"same","action":"next","value":{"id":"строка","event":"open"}},false]),
   json!("will resize")
 ]);
 cx.log.borrow_mut().clear();drop(original);assert!(watch.upgrade().is_none());
 let replacement=new_view("same",&cx,blocked);
 sink.emit(json!({"oldFrame":1}),&mut cx);
 assert!(cx.log.borrow().is_empty());
 assert_eq!(state(&replacement),json!([7,null,false]));
}
#[cfg_attr(test,test)]
fn real_action_serializer_preserves_failure_retry_and_null(){
 let mut cx=App::default();
 let blocked=Rc::new(Cell::new(true));
 let view=new_view("widget",&cx,blocked.clone());
 let sink=action(&view,&cx,"control");
 sink.emit(Value::Null,&mut cx);
 assert_eq!(state(&view),json!([7,"Действие не отправлено: fixture sender closed",false]));
 blocked.set(false);sink.emit(json!([1,"два"]),&mut cx);
 assert_eq!(state(&view),json!([8,null,true]));
 let log=cx.log.borrow();
 assert_eq!(log[0][1]["sequence"],8);assert_eq!(log[2][1]["sequence"],8);
 assert_eq!(log[0][1]["value"],Value::Null);assert!(log[0][1].get("value").is_some());
 assert_eq!(log[1],json!("notify"));assert_eq!(log[3],json!("will resize"));
}
#[cfg_attr(test,test)]
fn retained_stepper_stale_frame_cannot_commit_to_rebound_action(){
 let mut cx=App::default();
 let view=new_view("picker",&cx,Rc::new(Cell::new(false)));
 let opts=vec!["low".into(),"high".into()];
 let step=Rc::new(RefCell::new(Stepper::new(opts.clone(),Some(0),None,false,action(&view,&cx,"old"))));
 let mut sc=context(&step,&cx);
 step.borrow_mut().scrub_to(1,&mut sc);
 let stale=step.borrow().input_revision;
 assert!(step.borrow_mut().sync_options(&opts,Some(0),None,false,"current"));
 assert!(step.borrow().scrub.is_none());
 step.borrow_mut().scrub_to(0,&mut sc);
 Stepper::replay_release(&step,stale,&mut cx);
 assert_eq!(state(&view),json!([7,null,false]));
 let live=step.borrow().input_revision;
 Stepper::replay_release(&step,live,&mut cx);
 assert_eq!(state(&view),json!([8,null,true]));
 let sent=&cx.log.borrow()[2];
 assert_eq!(sent[1]["action"],"current");assert_eq!(sent[1]["value"],0);
}
#[cfg_attr(test,test)]
fn matrix(){
 let mut h=Sha256::new();let mut n=0;
 for start in ["first","", "режим.следующий"]{for next in [start,"another","", "😀"]{
 for acceptance in [[true,true],[true,false],[false,true],[false,false]]{for owner_alive in [false,true]{for replace in [false,true]{
 for (kind,payload) in [("direct",json!(null)),("direct",json!("слой")),("direct",json!([1,{},2])),
     ("direct",json!({"unicode":"漢","nested":{"label":"x"}})),("row",json!("preview")),("row",json!("open"))]{
  let mut cx=App::default();
  let blocked=Rc::new(Cell::new(!acceptance[0]));
  let original=new_view("fixed-view",&cx,blocked.clone());let mut sink=action(&original,&cx,start);
  if kind=="row"{sink.row("r✦",if payload=="open"{"open"}else{"preview"},&mut cx);}else{sink.emit(payload.clone(),&mut cx);}
  let first=state(&original);let weak=Rc::downgrade(&original);
  let alive=owner_alive.then(||original.clone());drop(original);
  assert_eq!(weak.upgrade().is_some(),owner_alive);
  let replacement=replace.then(||new_view("fixed-view",&cx,blocked.clone()));
  let changed=sink.rebind(next);
  blocked.set(!acceptance[1]);sink.emit(payload,&mut cx);
  let b=serde_json::to_vec(&json!([kind,start,next,changed,first,alive.as_ref().map(state),replacement.as_ref().map(state),*cx.log.borrow()])).unwrap();
  h.update((b.len() as u64).to_be_bytes());h.update(&b);n+=1;
 }}}}}}
 assert_eq!(n,1152);
 println!("widget action matrix {n}: {:x}",h.finalize());
}
#[cfg_attr(test,test)]
fn construction_has_one_fewer_owner_allocation_without_test_sink(){
 let cx=App::default();let view=new_view("fixture",&cx,Rc::new(Cell::new(false)));
 let mut context=context(&view,&cx);
 let borrowed=view.borrow();
 let (sink,n)=count(||borrowed.test_action("action-key",&mut context));
 assert_eq!(n,if DIRECT{1}else{2});
 println!("widget construction allocations {n}; widget type bytes {}",std::mem::size_of_val(&sink));
}
#[cfg(test)]
#[test]
fn custom_test_sink_still_observes_rebind_and_value(){
 let mut cx=App::default();
 let sent=Rc::new(RefCell::new(Vec::new()));
 let copy=sent.clone();
 let mut a=WidgetAction::new("old",move|name,value,_|copy.borrow_mut().push(json!([name,value])));
 a.row("one","preview",&mut cx);a.rebind("new");a.emit(Value::Null,&mut cx);
 assert_eq!(*sent.borrow(),vec![json!(["old",{"id":"one","event":"preview"}]),json!(["new",null])]);
}
pub(crate) fn run(){
 released_view_is_not_kept_alive_or_retargeted();
 real_action_serializer_preserves_failure_retry_and_null();
 retained_stepper_stale_frame_cannot_commit_to_rebound_action();
 matrix();construction_has_one_fewer_owner_allocation_without_test_sink();
}
}}
fn main(){ui::harness::run();}
