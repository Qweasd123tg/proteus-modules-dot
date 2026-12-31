use std::{sync::{Arc,LazyLock,atomic::{AtomicUsize,Ordering}},time::Duration};
use gpui_kit::*;
use gpui_kit::component::*;
use ::gpui::TestAppContext;
mod decode{
 use super::*;
 pub struct Preview {pub image:usize}
 pub fn large_while_owned(bytes:Vec<u8>,_:&std::sync::Weak<()>)->anyhow::Result<Preview>{Ok(Preview{image:bytes.len()})}
 pub fn large_shared_while_owned(bytes:Arc<Vec<u8>>,_:&std::sync::Weak<()>)->anyhow::Result<Preview>{
    DECODED.fetch_add(1,Ordering::Relaxed); Ok(Preview{image:bytes.len()})
 }
}
static DECODED:AtomicUsize=AtomicUsize::new(0);
static READS:AtomicUsize=AtomicUsize::new(0);
struct Bitmap(usize);
impl Bitmap{fn new(image:usize,_:Option<&mut App>)->Arc<Self>{Arc::new(Self(image))}}
mod tip{use super::*;pub fn dismiss(_: &mut Window,_:&mut App){}}
fn faded(name:SharedString)->impl IntoElement{div().child(name)}
mod old;mod new;
struct Workspace;
impl Render for Workspace{fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement{div().size_full()}}
fn pss()->u64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|l|l.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()}
fn main(){
 let candidate=std::env::args().any(|v|v=="new");
 let reduced=std::env::args().any(|v|v=="reduced");
 let count_arg:usize=std::env::var("COUNT").ok().map(|v|v.parse().unwrap()).unwrap_or(3);
 let size_arg:usize=std::env::var("SIZE").ok().map(|v|v.parse().unwrap()).unwrap_or(8*1024*1024);
 let mut app=TestAppContext::single();
 app.update(|cx|{gpui_kit::init(cx);cx.set_reduce_motion(reduced);});
 let visual=app.add_empty_window();
 visual.simulate_resize(size(px(1200.),px(1000.)));
 visual.update(|window,cx|{let view=cx.new(|_|Workspace);window.replace_root(cx,|window,cx|Root::new(view,window,cx));});
 let loader=if candidate {&*new::LOADER}else{&*old::LOADER};
 loader.0.try_send(()).unwrap();
 visual.run_until_parked();
 let base=pss();
 let mut retired=Vec::new();
 for i in 0..count_arg{
    let data=Arc::new(vec![i as u8+1;size_arg]); retired.push(Arc::downgrade(&data));
    visual.update(|window,cx|{
      let read=move||{READS.fetch_add(1,Ordering::Relaxed);Ok(data)};
      if candidate{new::open_with("queued".into(),read,decode::large_shared_while_owned,window,cx)}
      else{old::open_with("queued".into(),read,decode::large_shared_while_owned,window,cx)}
    });
    visual.update(|window,cx|window.draw(cx).clear(cx));
    visual.run_until_parked();
    assert_eq!(READS.load(Ordering::Relaxed),0);
    visual.update(|window,cx|window.close_dialog(cx));
    // Actual exit transition may keep the entity alive temporarily.
    for _ in 0..8{visual.cx.background_executor.advance_clock(Duration::from_millis(100));visual.update(|window,cx|window.draw(cx).clear(cx));visual.run_until_parked();}
 }
 let count=retired.iter().filter(|w|w.strong_count()>0).count();
 let held=pss();
 println!("before {base} after retired {held} retained {}",count);
 assert_eq!(count,if candidate{0}else{count_arg});
 assert_eq!(READS.load(Ordering::Relaxed),0);
 // A still-live viewer retains its source even if the caller drops it.
 let data=Arc::new(vec![77u8;size_arg]);let live=Arc::downgrade(&data);
 visual.update(|window,cx|{
  let read=move||{READS.fetch_add(1,Ordering::Relaxed);Ok(data)};
  if candidate{new::open_with("live".into(),read,decode::large_shared_while_owned,window,cx)}
  else{old::open_with("live".into(),read,decode::large_shared_while_owned,window,cx)}
 });
 visual.update(|window,cx|window.draw(cx).clear(cx));visual.run_until_parked();
 assert_eq!(live.strong_count(),1);
 loader.1.try_recv().unwrap();
 visual.run_until_parked();
 assert_eq!(READS.load(Ordering::Relaxed),1);
 assert_eq!(DECODED.load(Ordering::Relaxed),1);
 assert_eq!(live.strong_count(),0);
 assert!(retired.iter().all(|w|w.strong_count()==0));
 assert!(loader.0.is_empty());
 println!("released {}, exact reads/decode {}/{}",pss(),READS.load(Ordering::Relaxed),DECODED.load(Ordering::Relaxed));
}
