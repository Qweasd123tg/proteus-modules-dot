use std::{alloc::{GlobalAlloc, Layout, System}, sync::atomic::{AtomicUsize, Ordering::Relaxed}};
static CALLS:AtomicUsize=AtomicUsize::new(0);
struct Meter;
#[global_allocator] static METER:Meter=Meter;
unsafe impl GlobalAlloc for Meter {
 unsafe fn alloc(&self,l:Layout)->*mut u8 { CALLS.fetch_add(1,Relaxed); unsafe {System.alloc(l)} }
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 { CALLS.fetch_add(1,Relaxed); unsafe {System.realloc(p,l,n)} }
 unsafe fn dealloc(&self,p:*mut u8,l:Layout) { unsafe {System.dealloc(p,l)} }
}
struct Server {origin:String}
fn before(server: &Server, path:&str, query:&[(&str,&str)], session:Option<&str>)->String {
        let mut url = server.origin.clone() + path;
        let pairs: Vec<(&str, &str)> = query
            .iter()
            .copied()
            .chain(session.map(|session| ("session_dir", session)))
            .collect();
        for (index, (key, value)) in pairs.iter().enumerate() {
            url.push(if index == 0 { '?' } else { '&' });
            url.push_str(&encode(key));
            url.push('=');
            url.push_str(&encode(value));
        }
url
}
fn after(server: &Server, path:&str, query:&[(&str,&str)], session:Option<&str>)->String {
        let mut url = server.origin.clone() + path;
        let pairs = query
            .iter()
            .copied()
            .chain(session.map(|session| ("session_dir", session)));
        for (index, (key, value)) in pairs.enumerate() {
            url.push(if index == 0 { '?' } else { '&' });
            push_encoded(&mut url, key);
            url.push('=');
            push_encoded(&mut url, value);
        }
url
}
fn encode(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for byte in text.bytes() {
        match byte {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(byte as char)
            }
            _ => out.push_str(&format!("%{byte:02X}")),
        }
    }
    out
}
fn push_encoded(out: &mut String, text: &str) {
    const HEX: &[u8; 16] = b"0123456789ABCDEF";
    for byte in text.bytes() {
        match byte {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(byte as char)
            }
            _ => {
                out.push('%');
                out.push(HEX[(byte >> 4) as usize] as char);
                out.push(HEX[(byte & 0x0f) as usize] as char);
            }
        }
    }
}

fn main(){
 let server = Server{origin:"http://127.0.0.1:12345".into()};
 let query = [("name","tools/план & x+%"),("",""),("name","a=b")];
 for (q,s) in [(&query[..],Some("/chat & ж")),(&query[..0],None)]{
  let a0=CALLS.load(Relaxed);let a=std::hint::black_box(before(&server,"/fixture",q,s));let a1=CALLS.load(Relaxed);
  let b0=CALLS.load(Relaxed);let b=std::hint::black_box(after(&server,"/fixture",q,s));let b1=CALLS.load(Relaxed);
  assert_eq!(a,b);
  println!("query={} session={} before={} after={}: {}",q.len(),s.is_some(),a1-a0,b1-b0,a);
 }
}
