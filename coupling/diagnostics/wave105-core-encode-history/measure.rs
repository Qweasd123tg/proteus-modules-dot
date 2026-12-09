use proteus_contracts::app_protocol::AppTranscriptMessage;
use serde::{Serializer,ser::SerializeSeq};
use std::{alloc::{GlobalAlloc,Layout,System}, sync::atomic::{AtomicUsize, Ordering::Relaxed}};
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
struct A;
#[global_allocator] static ALLOC: A = A;
fn up(n:usize){PEAK.fetch_max(LIVE.fetch_add(n, Relaxed)+n,Relaxed);}
unsafe impl GlobalAlloc for A {
  unsafe fn alloc(&self,l:Layout)->*mut u8 { let p=unsafe{System.alloc(l)};if !p.is_null(){up(l.size())}p }
  unsafe fn dealloc(&self,p:*mut u8,l:Layout){LIVE.fetch_sub(l.size(),Relaxed);unsafe{System.dealloc(p,l)}}
  unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{
    let q=unsafe{System.realloc(p,l,n)};if !q.is_null(){if n>=l.size(){up(n-l.size())}else{LIVE.fetch_sub(l.size()-n,Relaxed);}}q
  }
}
struct SessionStore(usize);
impl SessionStore {
 fn rows(&self)->impl Iterator<Item=AppTranscriptMessage>{
   (0..self.0).map(|row| AppTranscriptMessage {
        role: if row%2==0 {"user"} else {"assistant"}.to_owned(),
        text: format!("{row} Ж {} \n", "normalized message body with ordinary repeated content. ".repeat(12)),
        message_id: Some(proteus_contracts::domain::MessageId::nil()),
        timestamp_ms: Some(0),
        phase: None,
        images: Vec::new(),tool:None,subagent:None,streaming:false,
   })
 }
 fn visit_fresh_transcript(&self, mut visit: impl FnMut(&AppTranscriptMessage)) -> Option<()> {
    let mut rows=self.rows();
    loop {
       let page:Vec<_>=rows.by_ref().take(50).collect();
       if page.is_empty(){break;}
       for row in page {visit(&row)}
    }
    Some(())
 }
}
fn cached_history_body(store: &SessionStore) -> Option<serde_json::Result<Vec<u8>>> {
    let mut body = Vec::with_capacity(128);
    let mut serializer = serde_json::Serializer::new(&mut body);
    let mut seq = serializer.serialize_seq(None).ok()?;
    let mut error = None;
    // Encode as pages are decoded, but make no bytes observable until all
    // pages and the final source identity check have succeeded.
    store.visit_fresh_transcript(|row| {
        if error.is_none() {
            error = seq.serialize_element(row).err();
        }
    })?;
    Some(match error {
        Some(error) => Err(error),
        None => seq.end().map(|()| body),
    })
}

fn peak(f:impl FnOnce()->Vec<u8>)->(usize,Vec<u8>){
 let base=LIVE.load(Relaxed);PEAK.store(base,Relaxed);let v=f();(PEAK.load(Relaxed)-base,v)
}
fn main(){
 assert_eq!(cached_history_body(&SessionStore(0)).unwrap().unwrap(),b"[]");
 println!("AppTranscriptMessage owner width: {} bytes",std::mem::size_of::<AppTranscriptMessage>());
 for n in [121,5_000,50_000] {
   let store=SessionStore(n);
   let (old,bytes)=peak(||{let messages:Vec<_>=store.rows().collect();serde_json::to_vec(&messages).unwrap()});
   let (new,projected)=peak(||cached_history_body(&store).unwrap().unwrap());
   assert_eq!(bytes,projected);
   println!("rows: {n}; JSON bytes: {}; modeled path peak Rust live allocations {} -> {} bytes",bytes.len(),old,new);
 }
}
