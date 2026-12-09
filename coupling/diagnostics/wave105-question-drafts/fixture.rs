#![allow(dead_code)]
extern crate self as gpui_kit;
extern crate self as proteus_contracts;
use std::{alloc::{GlobalAlloc, Layout, System}, cell::{Cell, Ref, RefCell}, marker::PhantomData, rc::Rc};

struct Counted;
thread_local! {static COUNTER: Cell<Option<usize>> = const { Cell::new(None) };}
#[global_allocator] static ALLOC: Counted = Counted;
unsafe impl GlobalAlloc for Counted {
    unsafe fn alloc(&self, layout: Layout)->*mut u8 {
        let _ = COUNTER.try_with(|c| if let Some(n)=c.get(){c.set(Some(n+1));});
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self,p:*mut u8, layout:Layout){ unsafe { System.dealloc(p,layout) } }
}
fn counted(f:impl FnOnce()) ->usize {
    COUNTER.with(|c| c.set(Some(0))); f(); COUNTER.with(|c| c.replace(None).unwrap())
}

pub struct App;
pub struct Window;
pub struct Entity<T>(Rc<RefCell<T>>);
impl<T> Clone for Entity<T> { fn clone(&self)->Self{Self(self.0.clone())} }
impl<T> Entity<T>{
    pub fn read(&self,_:&App)->Ref<'_,T>{self.0.borrow()}
    pub fn update<R>(&self,_:&mut App,f:impl FnOnce(&mut T,&mut Context<T>)->R)->R {
        f(&mut self.0.borrow_mut(),&mut Context::default())
    }
}
pub struct Subscription(Rc<Cell<usize>>);
impl Drop for Subscription {fn drop(&mut self){self.0.set(self.0.get()-1);}}
pub struct Context<T>{live:Rc<Cell<usize>>,pd:PhantomData<T>}
impl<T> Default for Context<T>{fn default()->Self{Self{live:Rc::new(Cell::new(0)),pd:PhantomData}}}
impl<T> Context<T>{
    pub fn new<U>(&mut self,f:impl FnOnce(&mut Context<U>)->U)->Entity<U> {
        Entity(Rc::new(RefCell::new(f(&mut Context::default()))))
    }
    pub fn subscribe_in<U,E>(&mut self,_:&Entity<U>,_:&mut Window,_f:impl FnMut(&mut T,&Entity<U>,&E,&mut Window,&mut Self)+'static)->Subscription {
        self.live.set(self.live.get()+1); Subscription(self.live.clone())
    }
    pub fn notify(&mut self){}
}

pub mod component { pub mod input {
    use crate::{Context,Window};
    pub enum InputEvent { Change, PressEnter {ctrl:bool}, Other }
    pub struct InputState{ text:String, pub secret:bool }
    impl InputState {
        pub fn new(_:&mut Window,_:&mut Context<Self>)->Self{Self{text:String::new(),secret:false}}
        pub fn placeholder(self,_:&str)->Self{self}
        pub fn masked(mut self,secret:bool)->Self{self.secret=secret;self}
        pub fn value(&self)->&str{&self.text}
        pub fn is_blank(&self)->bool{self.text.trim().is_empty()}
        pub fn set_value(&mut self,value:&str,_:&mut Window,_:&mut Context<Self>){self.text=value.to_owned();}
    }
}}
pub mod app_protocol { #[derive(Default)] pub struct AppPendingRequests{pub user_inputs:Vec<crate::contracts::UserInputRequest>} }
pub mod contracts {
    use std::collections::HashMap;
    pub struct Question{pub id:String}
    pub struct UserInputRequest{pub request_id:String,pub questions:Vec<Question>}
    pub struct UserInputAnswer(pub Vec<String>);
    impl UserInputAnswer{pub fn new(values:Vec<String>)->Self{Self(values)}}
    pub struct UserInputResponse(pub HashMap<String,UserInputAnswer>);
    impl UserInputResponse{pub fn new(answers:HashMap<String,UserInputAnswer>)->Self{Self(answers)}}
}

pub struct Chat;
impl Chat {
    fn next_question(&mut self,_:&str,_:&mut Window,_:&mut Context<Self>){}
}
#[path="src/ui/chat/user_input.rs"]
mod exact;
use contracts::{Question,UserInputRequest};
use app_protocol::AppPendingRequests;
use exact::UserInputDrafts;
const A:&str="request-key-for-alpha";
const B:&str="request-key-for-bravo";
const Q:&str="same-question-in-separate-requests";
const R:&str="other-question";
fn request(id:&str, questions:&[&str])->UserInputRequest{
    UserInputRequest{request_id:id.into(),questions:questions.iter().map(|s| Question{id:(*s).into()}).collect()}
}

#[test]
fn isolate_fields_reuse_handles_and_prune_no_longer_pending_requests(){
    let(mut a,mut w,mut cx)=(App,Window,Context::default());
    let mut drafts=UserInputDrafts::default();
    drafts.set_page(A, 20);
    assert_eq!(drafts.page(&request(A,&[Q,R])),1);
    assert_eq!(drafts.page(&request(B,&[Q,R])),0);
    drafts.toggle(A,Q,"One",true);
    let a0=drafts.text_input(A,Q,true,&mut w,&mut cx);
    let a1=drafts.text_input(A,Q,false,&mut w,&mut cx);
    let b0=drafts.text_input(B,Q,false,&mut w,&mut cx);
    assert!(Rc::ptr_eq(&a0.0,&a1.0));
    assert!(!Rc::ptr_eq(&a0.0,&b0.0));
    assert!(a1.read(&a).secret);
    assert!(!b0.read(&a).secret);
    assert_eq!(cx.live.get(),2);
    a0.update(&mut a, |input,cx| input.set_value("  Альфа 🙂  ",&mut w,cx));
    b0.update(&mut a, |input,cx| input.set_value(" Beta ",&mut w,cx));
    assert_eq!(drafts.response(&request(A,&[Q,R]),&a).0[Q].0,["One","Альфа 🙂"]);
    assert_eq!(drafts.response(&request(B,&[Q,R]),&a).0[Q].0,["Beta"]);
    drafts.clear(A,Q,&mut w,&mut a);
    assert!(!drafts.is_answered(A,Q,&a));
    assert!(drafts.response(&request(A,&[Q]),&a).0.is_empty());
    assert!(Rc::ptr_eq(&a0.0,&drafts.text_input(A,Q,true,&mut w,&mut cx).0));
    drafts.toggle(A,R,"transient",true);
    drafts.retain(&AppPendingRequests{user_inputs:vec![request(B,&[Q,R])]});
    assert_eq!(cx.live.get(),1);
    assert_eq!(drafts.page(&request(A,&[Q,R])),0);
    assert!(drafts.response(&request(A,&[Q,R]),&a).0.is_empty());
    assert_eq!(drafts.response(&request(B,&[Q,R]),&a).0[Q].0,["Beta"]);
    drafts.retain(&AppPendingRequests::default());
    assert_eq!(cx.live.get(),0);
}
#[test]
fn only_nonblank_and_selected_answers_are_emitted_in_original_order(){
    let(mut a,mut w,mut cx)=(App,Window,Context::default());
    let mut drafts=UserInputDrafts::default();
    assert_eq!(drafts.page(&request(A,&[])),0);
    let q=drafts.text_input(A,Q,false,&mut w,&mut cx);
    q.update(&mut a,|input,cx|input.set_value("　\n",&mut w,cx));
    assert!(!drafts.is_answered(A,Q,&a));
    drafts.toggle(A,Q,"Z",true);
    drafts.toggle(A,Q,"A",true);
    assert!(drafts.is_selected(A,Q,"Z"));
    assert!(drafts.is_answered(A,Q,&a));
    assert_eq!(drafts.response(&request(A,&[Q,R]),&a).0[Q].0,["Z","A"]);
    drafts.toggle(A,Q,"Z",true);
    drafts.toggle(A,Q,"one",false);
    assert!(!drafts.is_selected(A,Q,"A"));
    assert_eq!(drafts.response(&request(A,&[Q,R]),&a).0[Q].0,["one"]);
    drafts.toggle(A,R,"only label",false);
    drafts.clear(A,R,&mut w,&mut a);
    assert!(!drafts.is_answered(A,R,&a));
    assert!(!drafts.response(&request(A,&[Q,R]),&a).0.contains_key(R));
}
#[test]
fn warmed_card_lookup_and_missing_answer_do_not_need_temporary_strings(){
    let(a,mut w,mut cx)=(App,Window,Context::default());
    let mut drafts=UserInputDrafts::default();
    drafts.text_input(A,Q,false,&mut w,&mut cx);
    let present = counted(||{
        assert!(!drafts.is_answered(A,Q,&a));
        std::hint::black_box(drafts.text_input(A,Q,false,&mut w,&mut cx));
    });
    let absent=counted(|| {assert!(!std::hint::black_box(drafts.is_answered(A,R,&a)));});
    let expected=std::env::var("EXPECT_COUNTS").unwrap();
    assert_eq!(format!("{present},{absent}"),expected);
    eprintln!("warmed_card_allocations={present} missing_answer_allocations={absent}");
}
