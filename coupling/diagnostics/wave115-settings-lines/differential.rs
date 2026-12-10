#![allow(dead_code)]
#[path = "A/src/settings/mod.rs"] mod a;
#[path = "B/src/settings/mod.rs"] mod b;
use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell};
use serde_json::{Value, json};
#[derive(Clone,Copy,Default)]
struct Stats{calls:usize,live:usize,peak:usize}
thread_local! { static TALLY: Cell<Option<Stats>>=const{Cell::new(None)}; }
struct Measured;
#[global_allocator] static ALLOC:Measured=Measured;
fn changed(old:usize,new:usize) {
    let _=TALLY.try_with(|c| if let Some(mut s)=c.get() {
        if new>0 {s.calls+=1;}
        s.live=s.live.checked_sub(old).unwrap()+new;
        s.peak=s.peak.max(s.live);
        c.set(Some(s));
    });
}
unsafe impl GlobalAlloc for Measured {
    unsafe fn alloc(&self,l:Layout)->*mut u8{changed(0,l.size());unsafe{System.alloc(l)}}
    unsafe fn dealloc(&self,p:*mut u8,l:Layout){changed(l.size(),0);unsafe{System.dealloc(p,l)}}
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{changed(l.size(),n);unsafe{System.realloc(p,l,n)}}
}
fn measure<T>(f:impl FnOnce()->T)->(T,Stats){
    TALLY.with(|c| c.set(Some(Stats::default())));let out=f();
    (out,TALLY.with(|c|c.replace(None).unwrap()))
}
fn exact(value:&Value) {
    let old=a::schema::format_value(a::schema::TextFormat::Lines,value);
    let new=b::schema::format_value(b::schema::TextFormat::Lines,value);
    assert_eq!(old,new);
    assert_eq!(a::schema::parse_text(a::schema::TextFormat::Lines,&old),
               b::schema::parse_text(b::schema::TextFormat::Lines,&new));
}
#[test]
fn validates_string_arrays_and_keeps_separators_and_mixed_json_fallback(){
    let corpus=[json!(""),json!("  "),json!("abc"),json!("α\r\n\u{301}"),
       json!("🦀東京"),json!("\n"),json!(false),json!(null),json!({"nested":[1]}),json!([1,2])];
    let mut tested=0;
    for item in &corpus {exact(item);tested+=1;}
    for options in [&corpus[..],&corpus[..6]] {
        for len in 0..=4u32 {
            let radix=options.len();
            for i in 0..radix.pow(len) {
                let value=Value::Array((0..len).map(|k| options[(i/radix.pow(k))%radix].clone()).collect());
                exact(&value);tested+=1;
            }
        }
    }
    assert_eq!(b::schema::format_value(b::schema::TextFormat::Lines,&json!(["","line\n",""])),
        "\nline\n\n");
    assert_eq!(b::schema::format_value(b::schema::TextFormat::Lines,&json!(["line",2])),
        "[\n  \"line\",\n  2\n]");
    eprintln!("value_and_text_parities={tested}");
}
#[test]
fn a_large_editable_list_only_allocates_the_result(){
    let value=Value::Array((0..10_000).map(|i|json!(format!("profiles/references/field_{i:04}/путь"))).collect());
    let (old,stats_a)=measure(||a::schema::format_value(a::schema::TextFormat::Lines,&value));
    let (new,stats_b)=measure(||b::schema::format_value(b::schema::TextFormat::Lines,&value));
    assert_eq!(old,new);
    assert_eq!(stats_b.calls,1);
    assert_eq!(stats_b.peak,new.len());
    assert!(stats_a.peak>stats_b.peak && stats_a.calls>stats_b.calls);
    eprintln!("10000_lines_output_bytes={} alloc_realloc={}->{} peak_allocated_bytes={}->{}",
        new.len(),stats_a.calls,stats_b.calls,stats_a.peak,stats_b.peak);
}
