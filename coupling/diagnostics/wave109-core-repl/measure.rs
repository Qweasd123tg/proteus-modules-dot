use std::{alloc::{GlobalAlloc, Layout,System}, sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},hint::black_box};
struct A;
#[global_allocator] static ALLOC:A=A;
static ENABLE:AtomicBool=AtomicBool::new(false);
static N:AtomicUsize=AtomicUsize::new(0);
static B:AtomicUsize=AtomicUsize::new(0);
unsafe impl GlobalAlloc for A {
 unsafe fn alloc(&self,l:Layout)->*mut u8 {if ENABLE.load(Relaxed){N.fetch_add(1,Relaxed);B.fetch_add(l.size(),Relaxed);} unsafe{System.alloc(l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {if ENABLE.load(Relaxed){N.fetch_add(1,Relaxed);B.fetch_add(n,Relaxed);} unsafe{System.realloc(p,l,n)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn assistant_output_chunks(text: &str) -> impl Iterator<Item = (&str, bool)> {
    // Counts beyond the largest threshold do not affect the display pace.
    let char_count = text.chars().take(2_001).count();
    let batch_size = if char_count > 2_000 {
        32
    } else if char_count > 800 {
        16
    } else {
        8
    };
    let mut rest = text;
    std::iter::from_fn(move || {
        if rest.is_empty() {
            return None;
        }
        let boundary = rest
            .char_indices()
            .enumerate()
            .find_map(|(count, (offset, ch))| {
                (count + 1 == batch_size || ch == '\n').then_some(offset + ch.len_utf8())
            });
        let (chunk, tail) = rest.split_at(boundary.unwrap_or(rest.len()));
        rest = tail;
        Some((chunk, boundary.is_some()))
    })
}

fn assistant_output(rendered: &str) -> String {
    match rendered.split_once('\n') {
        Some((first, rest)) => format!("● {first}\n{rest}"),
        None => format!("● {rendered}"),
    }
}

fn old_tty(text:&str,mut emit:impl FnMut(&str,bool)) {
    let char_count = text.chars().count();
    let batch_size = if char_count > 2_000 {32} else if char_count > 800 {16} else {8};
    let mut buffer = String::new();
    let mut buffered = 0usize;
    for ch in text.chars() {
        buffer.push(ch);
        buffered += 1;
        if buffered >= batch_size || ch == '\n' {
            emit(&buffer,true);
            buffer.clear();
            buffered = 0;
        }
    }
    if !buffer.is_empty() {emit(&buffer,false);}
}
fn profile(f:impl FnOnce())->(usize,usize){
 N.store(0,Relaxed); B.store(0,Relaxed); ENABLE.store(true,Relaxed); f(); ENABLE.store(false,Relaxed);
 (N.load(Relaxed),B.load(Relaxed))
}
fn main() {
 use std::io::{self, Write as _};
 for n in [80, 5000, 50000, 1000000] {
  let text:String="Ж🦀界 answer with space\n    ".chars().cycle().take(n).collect();
  let mut previous=Vec::new();
  old_tty(&text,|part,paced|previous.push((part.to_owned(),paced)));
  assert!(assistant_output_chunks(&text).eq(previous.iter().map(|(p,w)|(p.as_str(),*w))));
  let a=profile(||old_tty(&text,|part,paced|{black_box((part,paced));}));
  let b=profile(||for x in assistant_output_chunks(&text) {black_box(x);});
  let plain_old = profile(||writeln!(io::sink(), "{}", assistant_output(black_box(&text))).unwrap());
  let plain_new = profile(||writeln!(io::sink(), "● {}", black_box(&text)).unwrap());
  let mut a_wire=Vec::new();
  let mut b_wire=Vec::new();
  writeln!(a_wire, "{}", assistant_output(&text)).unwrap();
  writeln!(b_wire, "● {text}").unwrap();
  assert_eq!(a_wire,b_wire);
  println!("{n} chars / {} bytes / {} pieces: TTY calls {} -> {}, requested {} -> {} bytes; plain prefix calls {} -> {}, requested {} -> {} bytes",text.len(),previous.len(),a.0,b.0,a.1,b.1,plain_old.0,plain_new.0,plain_old.1,plain_new.1);
 }
}
