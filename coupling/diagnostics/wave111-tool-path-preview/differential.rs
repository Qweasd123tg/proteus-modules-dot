#![allow(unused_imports,dead_code)]
use std::{alloc::{GlobalAlloc,Layout,System}, cell::Cell};
use serde_json::{Value, json};
#[path="A/src/tool_display/mod.rs"] mod a;
#[path="B/src/tool_display/mod.rs"] mod b;
struct CountAlloc;
thread_local! { static COUNTER:Cell<Option<usize>>=const{Cell::new(None)}; }
#[global_allocator] static ALLOC:CountAlloc=CountAlloc;
unsafe impl GlobalAlloc for CountAlloc {
    unsafe fn alloc(&self,l:Layout)->*mut u8{mark();unsafe{System.alloc(l)}}
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{mark();unsafe{System.realloc(p,l,n)}}
    unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn mark(){let _=COUNTER.try_with(|c|if let Some(n)=c.get(){c.set(Some(n+1));});}
fn count<T>(f:impl FnOnce()->T)->(T,usize){
    COUNTER.with(|c|c.set(Some(0))); let out=f(); (out,COUNTER.with(|c|c.replace(None).unwrap()))
}
#[test]
fn escaped_and_truncated_filenames_match_byte_for_byte() {
    let mut checks=0; 
    let chars=['a',' ','ß','\r','\n','\0','"','\\','ı','α','\u{200d}','\u{301}','\u{e0001}','🙂','\u{7f}'];
    let mut random=90077u64;
    for length in 0..=24 {for variant in 0..180 {
        let mut arr=Vec::new();
        for ix in 0..length {
            if variant%20==0 && ix==length-1 {arr.push(Value::Null);continue;}
            random=random.wrapping_mul(6364136223846793005).wrapping_add(1);
            let count=((random>>32) as usize)%290;
            let s:String=(0..count).map(|n|{
                random=random.wrapping_mul(6364136223846793005).wrapping_add(1);
                chars[((random>>31) as usize+n)%chars.len()]
            }).collect();
            arr.push(s.into());
        }
        let args=json!({"paths":arr});
        for name in ["read_many_files","custom"] {
            let expected=a::path_list_preview(name,&args);
            let actual=b::path_list_preview(name,&args);
            assert_eq!(expected,actual);
            if let Some(preview)=actual {assert_eq!(preview.lines().count(),length);assert!(preview.len()<=2000);}
            checks+=1;
        }
    }}
    eprintln!("comparisons={checks}");
}
#[test]
fn one_native_string_instead_of_many_formatter_allocations() {
    let args=json!({"paths":(0..20).map(|i| format!("src/workspace/module-{i}/sample\\tricky-\"name\".rs")).collect::<Vec<_>>()});
    let (a,x)=count(||a::path_list_preview("read_many_files",&args));
    let (b,y)=count(||b::path_list_preview("read_many_files",&args));
    assert_eq!(a,b);assert!(x>y);
    eprintln!("20_paths_allocations_and_reallocations={x}->{y}");
}
