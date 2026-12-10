#![allow(dead_code)]
#[path="A/exact.rs"] mod a;
#[path="B/exact.rs"] mod b;

use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell};
struct Counter;
thread_local! { static ALLOCATIONS: Cell<Option<usize>> = const { Cell::new(None) }; }
#[global_allocator] static ALLOC: Counter = Counter;
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout:Layout)->*mut u8 {
        let _=ALLOCATIONS.try_with(|c| if let Some(n)=c.get(){c.set(Some(n+1));});
        unsafe{System.alloc(layout)}
    }
    unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout){unsafe{System.dealloc(ptr,layout)}}
    unsafe fn realloc(&self,ptr:*mut u8,layout:Layout,size:usize)->*mut u8{
        let _=ALLOCATIONS.try_with(|c| if let Some(n)=c.get(){c.set(Some(n+1));});
        unsafe{System.realloc(ptr,layout,size)}
    }
}
fn count(f:impl FnOnce())->usize{
    ALLOCATIONS.with(|c|c.set(Some(0)));f();ALLOCATIONS.with(|c|c.replace(None).unwrap())
}
#[test]
fn rank_and_discovery_order_are_identical_with_ascii_and_unicode_fields() {
    let words=["abc","ABC def","Шрифт чата","ΟΣ","ΟΣ’","Ο","σΑ","XYZ İ", "İST", "i\u{307}", "A Σ", "aΣa", "", "deep\n blue", "deep\tBLUE"];
    let queries=["abc","DEF ABC","foo", "ШРИФТ ЧАТА","ΟΣ","ος","οσ","σ","Σ’","İ","i\u{307}","deep blue","bl de","x Σ","aσa"];
    let mut count=0;
    for title_shift in 0..words.len() {
        for field0 in 0..words.len() {
            for field1 in 0..words.len() {
                let fields=[words[field0],words[field1]];
                let longer=[words[field1],words[field0],"abc ОΣ"];
                let pattern=[
                    (words[title_shift],&fields[..]),
                    (words[(title_shift+4)%words.len()],&fields[..1]),
                    (words[(title_shift+6)%words.len()],&[][..]),
                    (words[(title_shift+9)%words.len()],&longer[..]),
                ];
                for query in queries {
                    assert_eq!(a::results(query,&pattern),b::results(query,&pattern),"{query:?}: {pattern:?}");
                    count+=1;
                }
            }
        }
    }
    let corpus=vec![("proper", &["ABCD","xyz"][..]);400];
    assert_eq!(a::results("abc", &corpus),b::results("abc",&corpus));
    eprintln!("query_corpora={}",count+1);
}
#[test]
fn warmed_ascii_multi_field_fallback_drops_its_two_per_candidate_allocations(){
    let fields=["MODEL PORTABLE HTTP status","Secondary Topic"];
    let was=a::count_miss_case(1000,&fields);
    let now=b::count_miss_case(1000,&fields);
    assert_eq!((was,now),(3000,1000));
    let unicode=["ОСОБЫЙ Σ","Secondary ТЕМА İ"];
    let was_unicode=a::count_miss_case(1000,&unicode);
    let now_unicode=b::count_miss_case(1000,&unicode);
    assert_eq!(was_unicode-now_unicode,1000);
    eprintln!("allocated calls ASCII={was}->{now}; Unicode={was_unicode}->{now_unicode}");
}
