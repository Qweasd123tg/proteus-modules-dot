#![allow(dead_code)]
use std::cell::RefCell;
use std::collections::HashMap;
use std::hint::black_box;
use std::time::Instant;
use opentui::prelude::*;
use opentui::testing::TestApp;
include!("types.rs");
struct Row { wrapper: View }
struct Model { mounted: Vec<RowKey> }
struct Fixture { scroll: ScrollBox, rows: RefCell<HashMap<RowKey, Row>>, model: RefCell<Model> }
include!("source-extracted.rs");
#[derive(Clone, Copy)]
enum Kind { Normal, Mixed, Excluded, Unknown, Zero, Equal }
fn fixture(n:usize, kind:Kind, verify:bool) -> (TestApp,Fixture) {
    let app=TestApp::new(120,40); app.set_verify(verify);
    // Same actual bounded transcript list layout/scroll widget, no synthetic geometry model in this measurement.
    let scroll=ScrollBox::new(app.app()).grow(1.0).basis(Length::Auto).sticky(false).scrollbars(false).layout_mode(LayoutMode::List);
    app.root().add(&scroll);
    let mut mounted=Vec::with_capacity(n); let mut rows=HashMap::with_capacity(n);
    for i in 0..n {
        let id=MessageKey(i as u32);
        let key=if matches!(kind,Kind::Excluded) { RowKey::Footer(id) } else if matches!(kind,Kind::Mixed) && i%7==3 { RowKey::Footer(id) } else {match i%3 {
            0=>RowKey::Message(id),
            1=>RowKey::Part(id,Part::Text(i)),
            _=>RowKey::Group(grouping::GroupId{message:id,part:None,kind:grouping::Kind::Activity,level:0}),
        }};
        mounted.push(key);
        if matches!(kind,Kind::Unknown) || matches!(kind,Kind::Mixed) && i%7==4 {continue;}
        // Actual positive-height native layout, plus zero-height and native equal-position aliases as adversarial controls.
        if matches!(kind,Kind::Equal) && i%2==1 {
            let prev: &Row = rows.get(&mounted[i-1]).unwrap();
            rows.insert(key,Row{wrapper:prev.wrapper.clone()});continue;
        }
        let height=if matches!(kind,Kind::Zero) || matches!(kind,Kind::Mixed) && i%7==5 {0} else {1+(i%7) as u16};
        let wrapper=View::new(app.app()).height(height).shrink(0.0);
        scroll.add(&wrapper); rows.insert(key,Row{wrapper});
    }
    app.present().unwrap();
    (app,Fixture{scroll,rows:RefCell::new(rows),model:RefCell::new(Model{mounted})})
}
fn bits(x:Option<(RowKey,f64)>)->Option<(RowKey,u64)>{x.map(|(k,y)|(k,y.to_bits()))}
#[test]
fn actual_native_layout_anchor_parity() {
    let mut comparisons=0;
    for (n,kind) in [(0,Kind::Normal),(1,Kind::Normal),(2,Kind::Normal),(10,Kind::Normal),(40,Kind::Normal),(60,Kind::Normal),(120,Kind::Normal),(240,Kind::Normal),(60,Kind::Mixed),(10,Kind::Unknown),(10,Kind::Zero),(10,Kind::Excluded),(20,Kind::Equal)] {
        let (app,f)=fixture(n,kind,true);
        if n==0 || matches!(kind,Kind::Excluded) {
            // Actual old/new anchor methods must both avoid the mutably borrowed rows map here.
            let _reconciling=f.rows.borrow_mut();
            assert_eq!(f.anchor_old(),None);assert_eq!(f.anchor_new(),None);
        }
        for (w,h) in [(120,40),(84,23)] {
            app.resize(w,h);app.present().unwrap();
            for top in [0.0,1.0,8.0,47.0,121.0,10000.0] {
                f.scroll.scroll_to(0.0,top);app.present().unwrap();
                assert_eq!(bits(f.anchor_old()),bits(f.anchor_new()),"native n={n} top={top} width={w} height={h}");
                // Count origin queries on the exact helper with genuine native rects; baseline row_y invokes one origin
                // for each positive-height eligible row. Also test the lazy empty/unknown/hidden path.
                let rows=f.rows.borrow();let model=f.model.borrow();let mut row_reads=0;let mut laid=0;let mut origins=0;
                let actual=choose_anchor(&model.mounted,f.scroll.scroll_position().1,|key|{
                    row_reads+=1; let rect=rows.get(key).map(|row|row.wrapper.rect());laid+=usize::from(rect.is_some_and(|r|r.height>0.0));rect
                },||{origins+=1;f.scroll.content_view().rect().screen_y});
                assert_eq!(bits(actual),bits(f.anchor_old()));assert_eq!(origins,usize::from(laid>0));
                assert!(row_reads<=n); comparisons+=1;
            }
        }
    }
    println!("NATIVE_PARITY comparisons={comparisons}");
}
#[test]
#[ignore]
fn timing() {
    let n:usize=std::env::var("N").unwrap().parse().unwrap();
    let loops:usize=std::env::var("LOOPS").unwrap().parse().unwrap();
    let mode=std::env::var("MODE").unwrap();let new=mode=="new";
    let case=std::env::var("CASE").unwrap();let kind=match case.as_str(){"normal"=>Kind::Normal,"mixed"=>Kind::Mixed,"excluded"=>Kind::Excluded,"unknown"=>Kind::Unknown,"zero"=>Kind::Zero,"equal"=>Kind::Equal,_=>panic!("case {case}")};
    let (app,f)=fixture(n,kind,false);let mut calls=0;let mut measured_ns=0u128;let mut digest=0u64;
    let mut anchors=None;
    for top in [0.0,20.0,80.0,180.0] {
        f.scroll.scroll_to(0.0,top);app.present().unwrap();assert_eq!(bits(f.anchor_old()),bits(f.anchor_new()));
        let count=f.model.borrow().mounted.iter().filter(|key|matches!(key,RowKey::Message(_) | RowKey::Part(..) | RowKey::Group(_))).filter(|key|f.rows.borrow().get(*key).is_some_and(|row|row.wrapper.rect().height>0.0)).count();
        if let Some(prior)=anchors {assert_eq!(prior,count,"laid out anchor count changed across positions");}else{anchors=Some(count);}
        for _ in 0..20 {black_box(if new {f.anchor_new()}else{f.anchor_old()});}
        let start=Instant::now();
        for _ in 0..loops {
            let result=black_box(if new {black_box(&f).anchor_new()}else{black_box(&f).anchor_old()});
            digest=digest.wrapping_mul(1099511628211)^result.map_or(0,|(_,y)|y.to_bits());
        }
        measured_ns+=start.elapsed().as_nanos();calls+=loops;
    }
    let anchors=anchors.unwrap();
    println!("BENCH mode={mode} case={case} n={n} calls={calls} eligible={anchors} origin_old={anchors} origin_new={} wall_ns={measured_ns} digest={digest:016x}",usize::from(anchors!=0));
}
