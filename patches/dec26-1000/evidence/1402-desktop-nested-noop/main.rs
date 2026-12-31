use gpui::{prelude::*, *};
use std::{sync::Arc, rc::Rc,cell::Cell, hint::black_box};
use serde_json::Value;
mod ui {
    pub(crate) mod layout_readiness { include!("readiness-body.rs"); }
}
use ui::layout_readiness::Token;
#[derive(Clone,Debug,PartialEq,Eq)]
struct Content {language:String,source:Arc<str>,context:Arc<Value>,source_revision:Option<u64>}
include!("payload.rs");
#[derive(Clone,Copy)] enum Placement {Block, Inline}
struct Routes {context:Arc<Value>}
impl Routes {
 fn context(&self, _:Placement,_:Option<&ContentView>,_:&App)->&Arc<Value>{&self.context}
}
struct ContentView {
 content:Arc<Content>,extension:String,layout_ready:Token,
 builds:Rc<Cell<usize>>,
}
impl ContentView {
    fn matches_renderer(&self, language: &str, renderer: Option<&str>) -> bool {
        renderer == Some(self.extension.as_ref()) && self.content.language == language
    }
    fn set_layout_parent(&self, parent: Option<&crate::ui::layout_readiness::Token>) {
        if let Some(parent) = parent {
            let linked = self.layout_ready.set_parent(parent);
            debug_assert!(linked, "content layout dependencies must be acyclic");
        }
    }
    fn reuse_child(
        entity: &Entity<Self>,
        language: &str,
        source: &str,
        renderer: Option<&str>,
        parent: Option<&crate::ui::layout_readiness::Token>,
        routes: &Routes,
        placement: Placement,
        cx: &mut App,
    ) -> bool {
        let view = entity.read_observed(cx);
        if !view.matches_renderer(language, renderer) {
            return false;
        }
        view.set_layout_parent(parent);
        let context = routes.context(placement, Some(view), cx);
        if let Some(next) = updated_content(&view.content, language, source, context, Arc::clone) {
            entity.update(cx, |view, cx| view.update_payload(Some(next), cx));
        }
        true
    }

 fn update_payload(&mut self,next:Option<Arc<Content>>,cx:&mut Context<Self>)->bool {
   if let Some(next)=next {
     self.layout_ready.set_ready(false);
     self.content=next;cx.notify();return true;
   }
   false
 }
}
impl Render for ContentView {
 fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement {
   self.builds.set(self.builds.get()+1);
   let color=if self.content.source.ends_with("changed\n"){red()}else{blue()};
   div().h(px(4.)).w(px(20.)).bg(color)
 }
}
fn old(v:&Entity<ContentView>,language:&str,source:&str,renderer:Option<&str>,parent:Option<&Token>,routes:&Routes,place:Placement,cx:&mut App)->bool{
 if !v.read_observed(cx).matches_renderer(language,renderer){return false}
 v.update(cx,|v,cx|{
   v.set_layout_parent(parent);
   let context=routes.context(place,Some(v),cx);
   let next=updated_content(&v.content,language,source,context,Arc::clone);
   v.update_payload(next,cx);
 });
 true
}
struct Host {
 children:Vec<Entity<ContentView>>, sources:Vec<String>,routes:Routes,parent:Token,new:bool,
 toggle:bool, change:bool
}
impl Render for Host {
 fn render(&mut self,_:&mut Window,cx:&mut Context<Self>)->impl IntoElement {
   let mut div=div().flex().flex_col().size(px(300.));
   for (i,(v,s)) in self.children.iter().zip(&self.sources).enumerate() {
      let source=if self.change&&self.toggle&&i==0 {"changed\n"}else{s.as_str()};
      let call=if self.new {ContentView::reuse_child}else{old};
      assert!(call(v,"mermaid",source,Some("mermaid-render"),Some(&self.parent),&self.routes,Placement::Block,cx));
      div=div.child(v.clone().into_any_element());
   }
   // Parent's own tail always changes on republish; children should not.
   div.child(gpui::div().size(px(2.)).bg(if self.toggle {green()}else{black()}))
 }
}
fn cpu()->u64 {
 let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
 t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64
}
fn fixture(app:&mut TestAppContext,n:usize,new:bool,change:bool,frames:usize)->(f64,usize,u64,Vec<String>) {
 let val:Value=serde_json::from_slice(&std::fs::read(format!("w-child-noop/sources-{n}.json")).unwrap()).unwrap();
 let sources:Vec<String>=val.as_array().unwrap().iter().map(|v|v["source"].as_str().unwrap().to_owned()).collect();
 let builds=Rc::new(Cell::new(0));
 let context=Arc::new(serde_json::json!({"languages":["mermaid","latex"],"contributors":{"mermaid":"mermaid-render","latex":"latex-render"}}));
 let win=app.add_window({
   let builds=builds.clone();
   move |_,cx|Host{
     children:sources.iter().map(|source|cx.new(|_|ContentView{
       content:Arc::new(Content{language:"mermaid".into(),source:source.as_str().into(),context:context.clone(),source_revision:Some(0)}),
       extension:"mermaid-render".into(),layout_ready:Token::default(),builds:builds.clone()
     })).collect(), sources, routes:Routes{context},parent:Token::default(),new,toggle:false,change
   }
 });
 let mut paint=|app:&mut TestAppContext|app.update_window(win.into(),|_,w,cx|{w.draw(cx).clear(cx);}).unwrap();
 paint(app);
 let first=builds.get();
 let t=cpu();
 for _ in 0..frames {
    win.update(app,|h,_,cx|{h.toggle=!h.toggle;cx.notify();}).unwrap();
    paint(app);
 }
 let time=(cpu()-t) as f64/frames as f64/1000.;
 let total=builds.get()-first;
 let (reused,quads)=app.update_window(win.into(),|_,w,_|{
     (w.layout_stats().views_reused,w.painted_quads().iter().map(|q|format!("{:?} {:?}",q.bounds,q.background)).collect())
 }).unwrap();
 win.update(app,|_,w,_|w.remove_window()).unwrap();
 (time,total,reused,quads)
}
fn main(){
 let mut app=TestAppContext::single();
 for n in [1,8,64] {
   for change in [false,true] {
     let frames=if n==64{50}else{200};
     for i in 0..7 {
       let(a,b,c)=if i%2==0{(fixture(&mut app,n,false,change,frames),fixture(&mut app,n,false,change,frames),fixture(&mut app,n,true,change,frames))}else{let c=fixture(&mut app,n,true,change,frames);(fixture(&mut app,n,false,change,frames),fixture(&mut app,n,false,change,frames),c)};
       assert_eq!(a.3,b.3);assert_eq!(a.3,c.3);
       println!("n={n} change={change} A={:.3}/{}/{} A={:.3}/{}/{} B={:.3}/{}/{}",a.0,a.1,a.2,b.0,b.1,b.2,c.0,c.1,c.2);
       black_box(&a.3);
     }
   }
 }
}
