#![allow(dead_code,unused_imports)]
use std::{collections::VecDeque,sync::{Arc,Mutex,atomic::{AtomicUsize,Ordering}},time::Instant,hint::black_box};
use serde::Deserialize;
mod wire;
use wire::*;
use uuid::Uuid;
const MAX_FRAME:usize=4*1024*1024;
struct Stream(AtomicUsize);
impl Stream { fn cancel(&self){self.0.fetch_add(1,Ordering::Relaxed);} }
#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum Reply {
    Paired,
    Ok,
    Created {
        chat: String,
    },
    Chats {
        chats: Vec<Chat>,
        #[serde(default)]
        folders: bool,
        #[serde(default)]
        summaries: bool,
    },
    Folders(Folders),
    Options {
        chat: String,
        settings: Vec<Setting>,
    },
    ToolDetail {
        chat: String,
        watch: Uuid,
        row: String,
        detail: ToolDetail,
    },
    History {
        chat: String,
        cursor: HistoryCursor,
        page: HistoryPage,
    },
    Child {
        chat: String,
        watch: Uuid,
        id: Uuid,
        before: Option<usize>,
        page: ChildPage,
    },
    State(State),
    Ping,
    Error {
        code: String,
    },
}
const MAX_PAGES: usize = 8;
const INITIAL_CREDIT: usize = 2;
const CREDIT_PER_READ: usize = 2;
const MAX_BYTES: usize = 2 * MAX_FRAME;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct Step {
    cursor: HistoryCursor,
    rows: Option<HistoryCursor>,
}
enum BufferedPage {
    Wire(Box<[u8]>),
    Decoded { reply: Box<Reply>, charged_bytes: usize },
}
struct Window {
    chat: String,
    pages: VecDeque<(Step, BufferedPage)>,
    bytes: usize,
    // A watch can arrive long before anyone scrolls or even show up in the
    // viewport. Warm a short head; earn deeper speculation by actually
    // consuming older pages on this same watch.
    credit: usize,
    next: Option<Step>,
    failed: bool,
}

impl Window {
    fn head(&self) -> Option<Step> {
        self.pages.front().map(|(step, _)| *step).or(self.next)
    }

    fn wanted(&self) -> Option<Step> {
        // Reserve room for even a maximum-size response before starting it.
        if self.failed
            || self.credit == 0
            || self.pages.len() >= MAX_PAGES
            || self.bytes > MAX_BYTES - MAX_FRAME
        {
            return None;
        }
        self.next
    }

}

#[cfg(not(candidate))]
#[derive(Default)]
struct Scheduler {
    window: Option<Window>,
    in_flight: Option<Arc<Stream>>,
    interactive: usize,
}

#[cfg(not(candidate))]
impl Scheduler {
    fn interrupt(&mut self) {
        if let Some(stream) = self.in_flight.take() {
            stream.cancel();
        }
    }

    fn select(&mut self, chat: &str, head: Option<Step>) -> bool {
        if self
            .window
            .as_ref()
            .is_some_and(|w| w.chat == chat && w.head() == head)
        {
            return false;
        }
        self.interrupt();
        self.window = head.map(|_| Window {
            chat: chat.to_owned(),
            pages: VecDeque::new(),
            bytes: 0,
            credit: INITIAL_CREDIT,
            next: head,
            failed: false,
        });
        self.window.is_some()
    }

    fn stop(&mut self) -> Option<Window> {
        // Preserve select("", None)'s same-window no-op edge.
        if self.window.as_ref().is_some_and(|w| w.chat.is_empty() && w.head().is_none()) {
            return None;
        }
        self.interrupt();
        self.window.take()
    }

    fn wanted(&self) -> Option<Step> {
        if self.interactive != 0 || self.in_flight.is_some() {
            return None;
        }
        self.window.as_ref()?.wanted()
    }
}

#[cfg(candidate)]
#[derive(Default)]
struct Scheduler {
    window: Option<Window>,
    in_flight: Option<Arc<Stream>>,
    interactive: usize,
}

#[cfg(candidate)]
impl Scheduler {
    fn interrupt(&mut self) {
        if let Some(stream) = self.in_flight.take() {
            stream.cancel();
        }
    }

    fn select(&mut self, chat: &str, head: Option<Step>) -> (bool, Option<Window>) {
        if self
            .window
            .as_ref()
            .is_some_and(|w| w.chat == chat && w.head() == head)
        {
            return (false, None);
        }
        self.interrupt();
        let next = head.map(|_| Window {
            chat: chat.to_owned(),
            pages: VecDeque::new(),
            bytes: 0,
            credit: INITIAL_CREDIT,
            next: head,
            failed: false,
        });
        let wanted = next.is_some();
        (wanted, std::mem::replace(&mut self.window, next))
    }

    fn stop(&mut self) -> Option<Window> {
        // Preserve select("", None)'s same-window no-op edge.
        if self.window.as_ref().is_some_and(|w| w.chat.is_empty() && w.head().is_none()) {
            return None;
        }
        self.interrupt();
        self.window.take()
    }

    fn wanted(&self) -> Option<Step> {
        if self.interactive != 0 || self.in_flight.is_some() {
            return None;
        }
        self.window.as_ref()?.wanted()
    }
}
fn step(i:usize)->Step{Step{cursor:HistoryCursor{watch:Uuid::from_u128(1),epoch:Uuid::from_u128(2),before:i,text_end:None},rows:None}}
fn mk(mode:usize)->Window{
 let head=step(5000);let mut pages=VecDeque::new();let mut bytes=0;
 if mode==1{let n=1024;pages.push_back((head,BufferedPage::Wire(vec![7;n].into_boxed_slice())));bytes+=n;}
 if mode==2 {
  // One prepared head fits its512KiB wire charge; two wire pages total <8MiB.
  let messages:Vec<Message>=(0..100).map(|i|serde_json::from_value(serde_json::json!({"id":format!("saved-{i}"),"role":"assistant","text":"x".repeat(3000),"streaming":false})).unwrap()).collect();
  pages.push_back((head,BufferedPage::Decoded{reply:Box::new(Reply::History{chat:"a".into(),cursor:head.cursor,page:HistoryPage{messages,older:Some(step(4900).cursor),clipped:false}}),charged_bytes:512*1024}));
  bytes+=512*1024;
  for i in 0..2{let n=3_500_000;pages.push_back((step(4900-i*100),BufferedPage::Wire(vec![7;n].into_boxed_slice())));bytes+=n;}
 }
 if mode==3{for i in 0..2{let n=MAX_FRAME-1;pages.push_back((step(5000-i*100),BufferedPage::Wire(vec![7;n].into_boxed_slice())));bytes+=n;}}
 Window{chat:"a".into(),pages,bytes,credit:0,next:Some(head),failed:false}
}
fn invoke(s:&Mutex<Scheduler>, head:Option<Step>)->(bool,u128,u128){
 let start=Instant::now();
 #[cfg(not(candidate))]
 let wanted={let mut g=s.lock().unwrap();g.select("a",head)};
 #[cfg(candidate)]
 let (wanted,retired)={let mut g=s.lock().unwrap();g.select("a",head)};
 let held=start.elapsed().as_nanos();
 #[cfg(candidate)]drop(retired);
 (wanted,held,start.elapsed().as_nanos())
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode:usize=args[1].parse().unwrap();let rounds:usize=args[2].parse().unwrap();
 let mut held=Vec::with_capacity(rounds);let mut total=Vec::with_capacity(rounds);
 for i in 0..rounds {
  let stream=Arc::new(Stream(AtomicUsize::new(0)));
  let state=Mutex::new(Scheduler{window:Some(mk(mode)),in_flight:Some(stream.clone()),interactive:usize::from(i%2==0)});
  let desired=(i%3!=0).then(||step(4000));
  let (wanted,lock,all)=invoke(black_box(&state),desired);
  assert_eq!(wanted,desired.is_some());assert_eq!(stream.0.load(Ordering::Relaxed),1);
  {
   let s=state.lock().unwrap();assert!(s.in_flight.is_none());assert_eq!(s.interactive,usize::from(i%2==0));assert_eq!(s.window.as_ref().and_then(Window::head),desired);if let Some(w)=&s.window{assert_eq!(w.credit,INITIAL_CREDIT);assert_eq!(w.bytes,0);assert!(w.pages.is_empty());assert!(!w.failed);}
  }
  held.push(lock);total.push(all);
 }
 held.sort_unstable();total.sort_unstable();
 println!("{mode} {rounds} {} {} {} {}",held[rounds/2],held[(rounds*9/10).min(rounds-1)],total[rounds/2],total[(rounds*9/10).min(rounds-1)]);
 // Same-window no-op does not cancel or drop existing pages.
 let stream=Arc::new(Stream(AtomicUsize::new(0)));
 let state=Mutex::new(Scheduler{window:Some(mk(1)),in_flight:Some(stream.clone()),interactive:0});
 let (wanted,_,_)=invoke(&state,Some(step(5000)));assert!(!wanted);assert_eq!(stream.0.load(Ordering::Relaxed),0);assert_eq!(state.lock().unwrap().window.as_ref().unwrap().bytes,1024);
}
