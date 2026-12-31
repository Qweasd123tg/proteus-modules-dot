use opencode_api::generated::SessionMessageAssistantTool;
use serde_json::{Value,json};
use opentui::prelude::*;
use opentui::testing::TestApp;
use opencode_ui::theme::{Theme,ThemeMode,Catalog};
use std::sync::Arc;
fn tool(code:&str, phase:&str, output:&str, failed:bool)->SessionMessageAssistantTool {
 let input=json!({"code":code});
 let state=match phase {
 "running"=>json!({"status":"running","input":input,"metadata":{"error":failed}}),
 "completed"=>json!({"status":"completed","input":input,"metadata":{"error":failed},"content":[{"type":"text","text":output}]}),
 _=>panic!()
 };
 serde_json::from_value(json!({"type":"tool","id":"c1","name":"execute","state":state,"time":{"created":1000,"ran":1001,"completed":if phase=="completed"{2000}else{0}}})).unwrap()
}
fn main(){let a: Vec<_> = std::env::args().collect();let lines=a[2].parse().unwrap();let n=a[3].parse().unwrap();let draw=a[5]=="draw";if a[1]=="old"{measure(|p|Box::new(old::Machine::new(p)),lines,n,&a[4],draw)}else{measure(|p|Box::new(new::Machine::new(p)),lines,n,&a[4],draw)}}
fn make_app()->(TestApp,Theme,Arc<opentui::syntax::SyntaxTheme>,ScrollBox){
 let app=TestApp::new(100,35);
 let theme=Catalog::default().load("opencode",ThemeMode::Dark).unwrap().theme;
 let syntax=opencode_ui::code::syntax_theme(&theme);
 let scroll=ScrollBox::new(&app).scrollbars(false).width(Length::Percent(100.0));
 app.root().add(&scroll);
 (app,theme,syntax,scroll)
}
fn code(lines:usize)->String {
 (0..lines).map(|i|format!("const x{i} = \"αβ wide line {} 🧪\"; // test\n", "x".repeat(i%23))).collect()
}
trait Machine {
 fn refresh(&mut self,part:&SessionMessageAssistantTool)->bool;
 fn redraw(&mut self,app:&App,theme:&Theme,syntax:&Arc<opentui::syntax::SyntaxTheme>,scroll:&ScrollBox,width:usize,cap:usize);
}
macro_rules! implement {
 ($ty:path) => { impl Machine for $ty {
 fn refresh(&mut self,part:&SessionMessageAssistantTool)->bool{ self.refresh(part) }
 fn redraw(&mut self,app:&App,theme:&Theme,syntax:&Arc<opentui::syntax::SyntaxTheme>,scroll:&ScrollBox,width:usize,cap:usize) {self.redraw(app,theme,syntax,scroll,width,cap)}
 }};
}
implement!(old::Machine); implement!(new::Machine);
fn trace(maker: impl FnOnce(&SessionMessageAssistantTool)->Box<dyn Machine>)->Vec<(opentui::native::Capture,(f64,f64),Option<String>,bool)> {
 let (app,theme,syntax,scroll)=make_app();
 let a=code(90); let b=a.replace("x45 =","y45 =");
 let states=[
 (tool("", "running","",false),96),
 (tool(&a,"running","",false),96),
 (tool(&a,"running","",true),96),
 (tool(&a,"completed","{\"a\":1}\n\nLogs:\nhello",false),96),
 (tool(&a,"completed","{\"a\":1}\n\nLogs:\nhello",false),84),
 (tool(&a,"completed",&json!({"many":vec![1;120]}).to_string(),false),84),
 (tool(&b,"completed","plain output 🚀",false),84),
 (tool(&b,"completed","plain output 🚀",false),84),
 (tool("", "running","",false),96),
 ];
 let mut machine=maker(&states[0].0);
 let mut trace=Vec::new();
 let mut prior_width=0;
 for (i,(part,width)) in states.iter().enumerate(){
  let changed=machine.refresh(part);
  if i==0 || changed || *width!=prior_width{
   machine.redraw(&app,&theme,&syntax,&scroll,*width,29);
  }
  prior_width=*width;
  let cap=app.render();
  if i==1 {
   app.drag((7,2),(18,2));
   assert!(app.selected_text().is_some(),"selection did not touch actual code pane");
  }
  if i==3 {scroll.scroll_to_bottom(); app.render();}
  trace.push((cap,scroll.scroll_position(),app.selected_text(),changed));
 }
 trace
}
#[test]fn retained_code_pane_screen_focus_selection_scroll_parity(){
 let old=trace(|part|Box::new(old::Machine::new(part)));
 let new=trace(|part|Box::new(new::Machine::new(part)));
 for (i,(a,b)) in old.iter().zip(&new).enumerate() {assert_eq!(a,b,"{i}");}
 assert!(old[2].2.is_none());
}
fn memory()->String{
 let a=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
 let b=std::fs::read_to_string("/proc/self/status").unwrap();
 format!("{} {}",a.lines().find(|x|x.starts_with("Pss_Anon:")).unwrap(),b.lines().find(|x|x.starts_with("VmHWM:")).unwrap())
}
fn measure(maker:impl FnOnce(&SessionMessageAssistantTool)->Box<dyn Machine>,lines:usize,loops:usize,mode:&str,draw:bool){
 let (app,theme,syntax,scroll)=make_app(); app.set_verify(false);
 let a=code(lines); let b=a.replace("x0 =", "y0 =");
 let states = match mode {
 "phase"=>vec![tool(&a,"running","",false),tool(&a,"completed","{\"a\":1}\n\nLogs:\nhello",false)],
 "changed"=>vec![tool(&a,"running","",false),tool(&b,"completed","result",false)],
 "steady"=>vec![tool(&a,"running","",false)],
 _=>panic!(),
 };
 let mut machine=maker(&states[0]);
 machine.redraw(&app,&theme,&syntax,&scroll,96,29); app.present().unwrap();
 let start=std::time::Instant::now(); let mut changes=0;
 for i in 0..loops {
 let part=&states[(i+1)%states.len()];
 if machine.refresh(part) { changes+=1; machine.redraw(&app,&theme,&syntax,&scroll,96,29); }
 if draw{app.present().unwrap();}
 }
 let ns=start.elapsed().as_nanos();
 println!("{ns} {changes} {} {}",a.len(),memory());
}
