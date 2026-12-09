extern crate proteus_contracts;
extern crate serde_json;
#[allow(dead_code)] mod message_text;
use std::{alloc::{GlobalAlloc,Layout,System}, sync::atomic::{AtomicU64,Ordering}, path::PathBuf};
use proteus_contracts::model_standard::{CanonicalMessage,ContentPart,MessageRole};
struct Meter;
static CALLS: AtomicU64=AtomicU64::new(0);
static VOLUME: AtomicU64=AtomicU64::new(0);
#[global_allocator] static METER: Meter=Meter;
unsafe impl GlobalAlloc for Meter {
 unsafe fn alloc(&self, l: Layout) -> *mut u8 {CALLS.fetch_add(1, Ordering::Relaxed);VOLUME.fetch_add(l.size() as u64, Ordering::Relaxed);unsafe{System.alloc(l)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{CALLS.fetch_add(1,Ordering::Relaxed);VOLUME.fetch_add(n as u64,Ordering::Relaxed);unsafe{System.realloc(p,l,n)}}
}
fn both(m:&CanonicalMessage){assert_eq!(message_text::message_text_len(m),message_text::message_text(m).as_deref().map(str::len));}
fn main(){
 use std::os::unix::ffi::OsStringExt;
 let cases=[ContentPart::Text{text:"abc".into()},ContentPart::Text{text:"".into()},ContentPart::FileRef{path: "".into(), content:None},ContentPart::FileRef{path: "".into(), content:Some("".into())},ContentPart::FileRef{path: "ёж/📀".into(), content:Some("a📁\n".into())},ContentPart::FileRef{path: std::ffi::OsString::from_vec(vec![b'z',255]).into(),content:Some("q".into())},ContentPart::Reasoning{text:"skip".into(),signature:None}];
 let mut n=0;
 both(&CanonicalMessage::new(MessageRole::User,vec![]));n+=1;
 for a in &cases {for b in &cases {for c in &cases {both(&CanonicalMessage::new(MessageRole::User,vec![a.clone(),b.clone(),c.clone()]));n+=1;}}}
 println!("parity_cases={n}");
 for (label,m) in [
 ("text-only",CanonicalMessage::text(MessageRole::User,"x".repeat(1048576))),
 ("8x1MiB", CanonicalMessage::new(MessageRole::User,(0..8).map(|_|ContentPart::FileRef{path:PathBuf::from("/fixture/f.txt"),content:Some("x".repeat(1048576))}).collect()))]{
 let a=CALLS.load(Ordering::Relaxed);let v=VOLUME.load(Ordering::Relaxed);
 let count=message_text::message_text_len(std::hint::black_box(&m)).unwrap();
 let da=CALLS.load(Ordering::Relaxed)-a;let dv=VOLUME.load(Ordering::Relaxed)-v;
 println!("{label} joined={count} alloc_realloc={da} requested_bytes={dv}");}
}
