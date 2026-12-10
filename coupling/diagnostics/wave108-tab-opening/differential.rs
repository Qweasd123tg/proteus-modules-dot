use std::{alloc::{GlobalAlloc, Layout, System}, cell::{Cell, RefCell}};
use serde_json::{Value, json};

struct Counter;
thread_local! { static ALLOCATIONS: Cell<Option<usize>> = const { Cell::new(None) }; }
#[global_allocator] static ALLOC: Counter = Counter;
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout:Layout)->*mut u8{
        let _=ALLOCATIONS.try_with(|count| if let Some(n)=count.get(){count.set(Some(n+1));});
        unsafe{System.alloc(layout)}
    }
    unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout){unsafe{System.dealloc(ptr,layout)}}
    unsafe fn realloc(&self,ptr:*mut u8,layout:Layout,size:usize)->*mut u8{
        let _=ALLOCATIONS.try_with(|count| if let Some(n)=count.get(){count.set(Some(n+1));});
        unsafe{System.realloc(ptr,layout,size)}
    }
}
fn measure(f:impl FnOnce())->usize {
    ALLOCATIONS.with(|c| c.set(Some(0))); f(); ALLOCATIONS.with(|c| c.replace(None).unwrap())
}
fn pane(id: usize, kind:usize, locked:bool) -> Value {
    let t = match kind {0=>None,1=>Some(format!("chat:/example/{id}")),2=>Some(format!("files:main-{id}")),_=>Some(format!("codex:thread-{id}"))};
    let tabs:Vec<_> = t.clone().into_iter().collect();
    json!({"pane":{"id":id,"tabs":tabs,"pinned":0,"active":t,"locked":locked}})
}
fn child(size:Value,node:Value)->Value {json!({"size":size,"node":node})}
fn build(shape:usize,kinds:[usize;3],focus:usize)->Value {
    let p0=pane(0,kinds[0],shape==2);
    let p1=pane(1,kinds[1],shape==3);
    let p2=pane(2,kinds[2],false);
    let col=json!({"split":{"axis":"column","children":[child(if shape==3{json!({"fixed":1024})}else{json!({"weight":1})},p1.clone()), child(json!({"weight":2}),p2.clone())]}});
    let node=match shape {
        0=>p0,
        1=>json!({"split":{"axis":"row","children":[child(json!({"weight":1}),p0),child(json!({"weight":1}),p1),child(json!({"weight":2}),p2)]}}),
        _=>json!({"split":{"axis":"row","children":[child(if shape==2{json!({"fixed":1620})}else{json!({"weight":1})},p0),child(json!({"weight":1}),col)]}}),
    };
    json!({"root":node,"focused":focus,"next_id":3})
}

#[test]
fn exact_layouts_open_the_same_tabs_and_request_the_same_split_permissions() {
    let mut count=0;
    for shape in 0..4 {for focus in [0,1,2,7] {for kinds in 0..4usize.pow(3) {
        let value=build(shape,[kinds%4,(kinds/4)%4,kinds/16],focus);
        let a:tabs_a::TabLayout=serde_json::from_value(value.clone()).unwrap();
        let b:tabs_b::TabLayout=serde_json::from_value(value).unwrap();
        for id in ["chat:/example/new", "codex:new", "files:new", "chat:/example/1", "files:main-2"] {
            for allow in [false,true] {for preview in [false,true] {
                let (mut a,mut b)=(a.clone(),b.clone());
                let seen_a=RefCell::new(Vec::new()); let seen_b=RefCell::new(Vec::new());
                let split_a=|p:tabs_a::PaneId| {seen_a.borrow_mut().push(p.0);allow};
                let split_b=|p:tabs_b::PaneId| {seen_b.borrow_mut().push(p.0);allow};
                if preview { a.open_preview(id,split_a); b.open_preview(id,split_b); }
                else { a.open(id,split_a); b.open(id,split_b); }
                assert_eq!(a.validate(),b.validate());
                assert_eq!(seen_a,seen_b);
                // Debug includes live-only history and recent-closed state.
                assert_eq!(format!("{a:?}"),format!("{b:?}"));
                count+=1;
            }}
        }
    }}}
    eprintln!("route_variants={count}");
}
#[test]
fn reference_geometry_is_not_reallocated_at_every_screen_edge() {
    let mut a=tabs_a::TabLayout::default();
    a.open("chat:/example/current", |_|false);
    let mut b=tabs_b::TabLayout::default();
    b.open("chat:/example/current", |_|false);
    let before=measure(||a.open("files:new", |_|false));
    let after=measure(||b.open("files:new", |_|false));
    assert_eq!(format!("{a:?}"),format!("{b:?}"));
    assert!(before>=after+3);
    eprintln!("document beside current chat without split geometry, alloc/realloc={before}->{after}");
}
