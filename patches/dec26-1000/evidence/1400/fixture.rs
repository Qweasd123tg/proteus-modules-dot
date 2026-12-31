#![allow(dead_code,unused_imports)]
use std::rc::Rc;
use std::cell::RefCell;
use std::borrow::Cow;
use opentui::input::strip_ansi_sequences;
mod old {
use super::*;
#[derive(Clone,Copy)] pub enum Copied{Code,Output}
pub struct Live{pub snapshot:RefCell<Option<Snapshot>>,given:Option<Shown>}
pub struct Snapshot{pub code:Option<Rc<String>>,output:Option<String>,phase:Phase}
struct Shown{code:Option<Rc<String>>,text:Option<String>}
#[derive(Clone, Copy, PartialEq)]
enum Phase {
    Receiving,
    Running { failed: bool },
    Finished { failed: bool, completed: bool, took_ms: Option<f64> },
}



impl Snapshot{
    fn cleaned_output(&self) -> Option<String> {
        let raw = self.output.as_deref()?;
        let raw = if matches!(self.phase, Phase::Finished { completed: true, .. }) { raw.trim() } else { raw };
        Some(strip_ansi_sequences(raw)).filter(|text| !text.is_empty())
    }
}


impl Live{
    fn copy_text(&self, kind: Copied) -> Option<Cow<'_, str>> {
        if let Some(given) = &self.given {
            return match kind {
                Copied::Code => given.code.as_deref().map(String::as_str),
                Copied::Output => given.text.as_deref(),
            }
            .map(Cow::Borrowed);
        }
        let snapshot = self.snapshot.borrow();
        let snapshot = snapshot.as_ref()?;
        // Copy needs only one source field, not the displayed code, pretty JSON and its layout.
        match kind {
            Copied::Code => snapshot.code.as_deref().cloned(),
            Copied::Output => snapshot.cleaned_output(),
        }
        .map(Cow::Owned)
    }
}


impl Live {
 pub fn make(code:Option<Rc<String>>,output:Option<String>,given:bool,completed:bool)->Self{
 if given{Self{snapshot:RefCell::new(None),given:Some(Shown{code,text:output})}}
 else {Self{snapshot:RefCell::new(Some(Snapshot{code,output,phase:Phase::Finished{failed:false,completed,took_ms:None}})),given:None}}
 }
 pub fn copy<R>(&self,kind:usize,f:impl FnOnce(Option<&str>)->R)->R{
 let result=self.copy_text(if kind==0{Copied::Code}else{Copied::Output});
 f(result.as_ref().map(|x|x.as_ref()))
 }
}
}
mod new {
use super::*;
#[derive(Clone,Copy)] pub enum Copied{Code,Output}
pub struct Live{pub snapshot:RefCell<Option<Snapshot>>,given:Option<Shown>}
pub struct Snapshot{pub code:Option<Rc<String>>,output:Option<String>,phase:Phase}
struct Shown{code:Option<Rc<String>>,text:Option<String>}
#[derive(Clone, Copy, PartialEq)]
enum Phase {
    Receiving,
    Running { failed: bool },
    Finished { failed: bool, completed: bool, took_ms: Option<f64> },
}


enum CopyText<'a> {
    Borrowed(&'a str),
    Shared(Rc<String>),
    Owned(String),
}

impl CopyText<'_> {
    fn as_str(&self) -> &str {
        match self {
            Self::Borrowed(text) => text,
            Self::Shared(text) => text.as_str(),
            Self::Owned(text) => text.as_str(),
        }
    }
}


impl Snapshot{
    fn cleaned_output(&self) -> Option<String> {
        let raw = self.output.as_deref()?;
        let raw = if matches!(self.phase, Phase::Finished { completed: true, .. }) { raw.trim() } else { raw };
        Some(strip_ansi_sequences(raw)).filter(|text| !text.is_empty())
    }
}


impl Live{
    fn copy_text(&self, kind: Copied) -> Option<CopyText<'_>> {
        if let Some(given) = &self.given {
            return match kind {
                Copied::Code => given.code.as_deref().map(String::as_str),
                Copied::Output => given.text.as_deref(),
            }
            .map(CopyText::Borrowed);
        }
        let snapshot = self.snapshot.borrow();
        let snapshot = snapshot.as_ref()?;
        // Copy needs only one source field, not the displayed code, pretty JSON and its layout.
        match kind {
            Copied::Code => snapshot.code.clone().map(CopyText::Shared),
            Copied::Output => snapshot.cleaned_output().map(CopyText::Owned),
        }
    }
}


impl Live {
 pub fn make(code:Option<Rc<String>>,output:Option<String>,given:bool,completed:bool)->Self{
 if given{Self{snapshot:RefCell::new(None),given:Some(Shown{code,text:output})}}
 else {Self{snapshot:RefCell::new(Some(Snapshot{code,output,phase:Phase::Finished{failed:false,completed,took_ms:None}})),given:None}}
 }
 pub fn copy<R>(&self,kind:usize,f:impl FnOnce(Option<&str>)->R)->R{
 let result=self.copy_text(if kind==0{Copied::Code}else{Copied::Output});
 f(result.as_ref().map(|x|x.as_str()))
 }
}
}
use std::time::Instant;
use std::hint::black_box;
fn hwm()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find_map(|s|s.strip_prefix("VmHWM:")).unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn cpu()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn verify(){
let mut count=0;
for code in [None,Some(""),Some(" x α😀\r\n \0"),Some("a\u{1b}[31m")]{
 for result in [None,Some(""),Some(" \t"),Some(" α\r\n "),Some(" \u{1b}[32mresult\u{1b}[0m \n"),Some("\0x"),Some("\u{1b}[31m")]{
 for given in [false,true]{for completed in [false,true]{for k in 0..2{
 let code=code.map(|s|Rc::new(s.to_owned()));let out=result.map(str::to_owned);
 let a=old::Live::make(code.clone(),out.clone(),given,completed);let b=new::Live::make(code.clone(),out,given,completed);
 assert_eq!(a.copy(k,|s|s.map(str::to_owned)),b.copy(k,|s|s.map(str::to_owned)));count+=1;
 }}}
 }
}
let code=Rc::new("const α=1;".repeat(10000));let b=new::Live::make(Some(code.clone()),None,false,true);
b.copy(0,|s|{let s=s.unwrap();assert_eq!(s.as_ptr(),code.as_ptr());b.snapshot.borrow_mut().take();assert_eq!(s,code.as_str());});
assert_eq!(Rc::strong_count(&code),1);
println!("{count} exact old/new copy outcomes incl NUL/ANSI/whitespace plus owner transfer during callback");
}
// Test-only synchronous sink. Preserve the actual clipboard preflight NUL filtering.
// OS clipboard transfer/output retention is not measured.
fn sink(s:Option<&str>,record:bool)->usize{
 let Some(s)=s else{return 0};
 let v=if s.as_bytes().contains(&0){Cow::Owned(s.replace('\0',""))}else{Cow::Borrowed(s)};
 if record{black_box(v.as_ref().to_owned()).len()}else{black_box(v.as_ref()).len()}
}
fn batch(new:bool,n:usize,reps:usize,kind:usize,given:bool,record:bool,nul:bool)->(f64,f64,usize,u64,u64){
let raw=if nul{format!("{}\0","x".repeat(n.saturating_sub(1)))}else{"x".repeat(n)};
let code=Rc::new(raw.clone());
let mut sum=0;
if new{
 let v=new::Live::make(Some(code),Some(raw),given,true);let initial=hwm();let c=cpu();let t=Instant::now();
 for _ in 0..reps{sum+=black_box(&v).copy(kind,|s|sink(s,record))}
 (t.elapsed().as_nanos()as f64/reps as f64,(cpu()-c)as f64/reps as f64,sum,initial,hwm())
}else{
 let v=old::Live::make(Some(code),Some(raw),given,true);let initial=hwm();let c=cpu();let t=Instant::now();
 for _ in 0..reps{sum+=black_box(&v).copy(kind,|s|sink(s,record))}
 (t.elapsed().as_nanos()as f64/reps as f64,(cpu()-c)as f64/reps as f64,sum,initial,hwm())
}
}
fn main(){
 let a:Vec<_>=std::env::args().collect();if a.len()==1{verify();return}
 let n=a[2].parse().unwrap();let reps=a[3].parse().unwrap();let k=a[4].parse().unwrap();let g=a[5]=="given";let record=a[6]=="record";let nul=a[7]=="nul";
 if a[1]=="control"{for _ in 0..7{let x=batch(false,n,reps,k,g,record,nul);let y=batch(false,n,reps,k,g,record,nul);let z=batch(true,n,reps,k,g,record,nul);let q=batch(false,n,reps,k,g,record,nul);assert_eq!(x.2,z.2);println!("wall aa {:.3} b {:.3}; cpu aa {:.3} b {:.3}; ns {:.1} {:.1}",y.0/((x.0+q.0)/2.),z.0/((x.0+q.0)/2.),y.1/((x.1+q.1)/2.),z.1/((x.1+q.1)/2.),x.0,z.0);}return}
 let b=batch(a[1]=="new",n,reps,k,g,record,nul);println!("{} {n} {reps} {k} {g} {record} {nul} ns={} cpu={} sum={} initial={} peak={}",a[1],b.0,b.1,b.2,b.3,b.4);
}
