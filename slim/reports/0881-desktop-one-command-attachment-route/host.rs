#![allow(dead_code)]
extern crate self as gpui_kit;
use std::{
    cell::{RefCell,Cell},collections::{HashMap,VecDeque},future::Future,
    path::{Path,PathBuf},pin::Pin,rc::{Rc,Weak},sync::Arc,
    task::{Context as PollContext,Poll,Waker},
};
use proteus_contracts::app_protocol::config::ConfigSummary;

mod declarative{pub mod protocol{
    pub use proteus_contracts::app_protocol::settings::SessionSettingUpdate as SessionSetting;
    use super::super::*;
    pub enum Outgoing{CommandResult{context:String,id:String,session_dir:PathBuf,config:Option<Arc<ConfigSummary>>,error:Option<String>}}
}}
mod ui{pub mod extensions{pub mod host{pub(crate) use crate::Host;}}}
use declarative::protocol::{Outgoing,SessionSetting};

#[derive(Clone,Default)]
struct App(Rc<State>);
#[derive(Default)]
struct State{
    jobs:RefCell<VecDeque<Pin<Box<dyn Future<Output=()>>>>>,
    trace:RefCell<Vec<Event>>,
}
#[derive(Debug,Clone,PartialEq,Eq,serde::Serialize)]
enum Event{
    Call(String,PathBuf,serde_json::Value),
    Apply(String,String,bool),
    Notice(String,String),
    Result(String,String,PathBuf,Option<String>,Option<String>),
}
impl App{
    fn note(&self,e:Event){self.0.trace.borrow_mut().push(e);}
    fn trace(&self)->Vec<Event>{self.0.trace.borrow().clone()}
    fn tick(&self){
        let mut polled=std::mem::take(&mut*self.0.jobs.borrow_mut());
        let mut cx=PollContext::from_waker(Waker::noop());
        for mut f in polled.drain(..){
            if f.as_mut().poll(&mut cx).is_pending(){self.0.jobs.borrow_mut().push_back(f);}
        }
    }
    fn finish(&self){
        for _ in 0..100 {if self.0.jobs.borrow().is_empty(){return;}self.tick();}
        panic!("fixture task did not settle")
    }
    fn entity<T>(&self, value:T)->Entity<T>{Entity(Rc::new(RefCell::new(value)))}
}

struct Entity<T>(Rc<RefCell<T>>);
struct WeakEntity<T>(Weak<RefCell<T>>);
impl<T> Clone for Entity<T>{fn clone(&self)->Self{Self(self.0.clone())}}
impl<T> Clone for WeakEntity<T>{fn clone(&self)->Self{Self(self.0.clone())}}
impl<T> Entity<T>{
    fn downgrade(&self)->WeakEntity<T>{WeakEntity(Rc::downgrade(&self.0))}
    fn update<R>(&self,cx:&mut impl GetApp,f:impl FnOnce(&mut T,&mut Context<T>)->R)->R{
        let mut local=Context{app:cx.app().clone(),me:self.downgrade()};
        f(&mut self.0.borrow_mut(),&mut local)
    }
}
impl<T> WeakEntity<T>{
    fn upgrade(&self)->Option<Entity<T>>{self.0.upgrade().map(Entity)}
    fn update<R>(&self,cx:&mut impl GetApp,f:impl FnOnce(&mut T,&mut Context<T>)->R)->Result<R,()>{
        self.upgrade().map(|entity|entity.update(cx,f)).ok_or(())
    }
}
struct Context<T>{app:App,me:WeakEntity<T>}
trait GetApp{fn app(&self)->&App;}
impl GetApp for App{fn app(&self)->&App{self}}
impl<T> GetApp for Context<T>{fn app(&self)->&App{&self.app}}
struct AsyncApp(App);
impl GetApp for AsyncApp{fn app(&self)->&App{&self.0}}
struct Task;
impl Task{fn detach(self){}}
impl<T:'static> Context<T>{
    fn spawn<F>(&self,f:F)->Task
    where F:for<'a> AsyncFnOnce(WeakEntity<T>,&'a mut AsyncApp)+'static{
        let me=self.me.clone();let mut cx=AsyncApp(self.app.clone());
        let task=Box::pin(async move{f(me,&mut cx).await;});
        self.app.0.jobs.borrow_mut().push_back(task);Task
    }
}
struct Background;
struct Deferred<F:Future>{future:Pin<Box<F>>,hold:bool}
impl<F:Future> Future for Deferred<F>{
    type Output=F::Output;
    fn poll(self:Pin<&mut Self>,cx:&mut PollContext<'_>)->Poll<Self::Output>{
        let this=self.get_mut();
        if std::mem::take(&mut this.hold){Poll::Pending}else{this.future.as_mut().poll(cx)}
    }
}
impl Background{
    fn spawn<F:Future>(&self,future:F)->Deferred<F>{Deferred{future:Box::pin(future),hold:true}}
}
impl AsyncApp{fn background_executor(&self)->Background{Background}}

struct Chat{identity:String}
impl Chat{
    fn apply_local_config(&mut self,c:ConfigSummary,cx:&mut Context<Self>)->Arc<ConfigSummary>{
        cx.app.note(Event::Apply(self.identity.clone(),c.display_text.clone(),true));Arc::new(c)
    }
    fn apply_config(&mut self,c:ConfigSummary,cx:&mut Context<Self>)->Arc<ConfigSummary>{
        cx.app.note(Event::Apply(self.identity.clone(),c.display_text.clone(),false));Arc::new(c)
    }
    fn show_notice(&mut self,error:String,cx:&mut Context<Self>){cx.app.note(Event::Notice(self.identity.clone(),error));}
}
#[derive(Clone)]
struct Api{identity:String,app:App,reports_catalog_pending:bool,refuses:bool}
impl Api{
    fn set_session_setting(&self,session:&Path,setting:SessionSetting)->anyhow::Result<(ConfigSummary,bool)>{
        self.app.note(Event::Call(self.identity.clone(),session.into(),serde_json::to_value(&setting).unwrap()));
        if self.refuses {anyhow::bail!("ordinary backend refusal for {}",self.identity);}
        let display_text=format!("{} {}",setting.id,setting.value);
        Ok((ConfigSummary{display_text,..Default::default()},self.reports_catalog_pending))
    }
}
#[derive(Clone)]
pub(crate) struct Host{identity:String,session:Option<PathBuf>,api:Option<Api>,chat:WeakEntity<Chat>}
impl Host{
    fn session_dir<T>(&self,_:&Context<T>)->Option<PathBuf>{self.session.clone()}
    fn api<T>(&self,_:&Context<T>)->Option<Api>{self.api.clone()}
    fn chat<T>(&self,_:&Context<T>)->Option<Entity<Chat>>{self.chat.upgrade()}
}
struct Scope{host:Host}
struct Attached{view:WeakEntity<()>,context:String,host:Host}
struct ViewMap<T>(HashMap<String,T>,Cell<usize>);
impl<T> Default for ViewMap<T>{fn default()->Self{Self(HashMap::new(),Cell::new(0))}}
impl<T> ViewMap<T>{
    fn get(&self,id:&str)->Option<&T>{self.1.set(self.1.get()+1);self.0.get(id)}
    fn count(&self)->usize{self.1.get()}
}
mod runtime{
    use super::*;
    struct Runtime{
        app:App, generation:u64, settings:VecDeque<commands::Setting>,
        settings_bytes:usize, setting_running:bool,views:ViewMap<Attached>,scopes:HashMap<String,Scope>,
    }
    impl Runtime{
        fn send(&mut self,message:&Outgoing){
            let Outgoing::CommandResult{context,id,session_dir,config,error}=message;
            self.app.note(Event::Result(context.clone(),id.clone(),session_dir.clone(),
                config.as_ref().map(|c|c.display_text.clone()),error.clone()));
        }
    }
    __HOST_ROUTE__
    #[path="../commands.rs"] mod commands;
    #[path="../matrix.rs"] mod matrix;
}
