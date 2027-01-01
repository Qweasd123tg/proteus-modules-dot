#![allow(dead_code)]
// Standalone source-linked Draft proxy phase, not native Android/Java.
// Actual #1347 composed old and exact V1 candidate reachable methods,
// with unrelated grapheme import/navigation omitted (no stubs/deps).
#[path="draft-old.rs"] mod old;
#[path="draft-new.rs"] mod new;
use std::{hint::black_box,ops::Range,time::Instant};
#[global_allocator] static SYSTEM:std::alloc::System=std::alloc::System;
const TOKEN:u64=9;
const CASES:[&str;14]=[
    "short-commit","short-compose","short-selection","mixed16k-commit",
    "mixed96k-commit","cjk96k-compose","mixed96k-compose",
    "mixed96k-earlier-mark","mixed96k-far-selection","mixed96k-selection",
    "ascii96k-tail","ascii96k-middle","cjk8191-commit","cjk8192-commit",
];
struct Case {
    source:String, initial:(usize,usize), initial_mark:Option<(usize,usize)>,
    packets:[String;2], edits:u64, origin:usize,
}
fn packet(a:usize,b:usize,mark:Option<(usize,usize)>,from:usize,to:usize,change:&str)->String{
    let (s,e)=mark.unwrap_or((0,0));
    format!("{TOKEN}:{a}:{b}:{s}:{e}:{from}:{to}:{change}")
}
fn make(name:&str)->Case {
    let (mut source,tail,kind)=match name{
        "short-commit"=>("short ".to_owned(),"tail","commit"),
        "short-compose"=>("short 🧪".to_owned(),"tail","compose"),
        "short-selection"=>("short ".to_owned(),"tail","selection"),
        "mixed16k-commit"=>("aЯ🧪".repeat(16*1024/7),"tail","commit"),
        "mixed96k-commit"=>("aЯ🧪".repeat(96*1024/7),"tail","commit"),
        "cjk96k-compose"=>("界".repeat(96*1024/3),"tail","compose"),
        "mixed96k-compose"=>("aЯ🧪".repeat(96*1024/7),"tail","compose"),
        "mixed96k-earlier-mark"=>("aЯ🧪".repeat(96*1024/7),"tail","earlier-mark"),
        "mixed96k-far-selection"=>("aЯ🧪".repeat(96*1024/7),"tail","far-selection"),
        "mixed96k-selection"=>("aЯ🧪".repeat(96*1024/7),"tail","selection"),
        "ascii96k-tail"=>("x".repeat(96*1024),"","commit"),
        "ascii96k-middle"=>("x".repeat(96*1024-8),"tail1234","commit"),
        "cjk8191-commit"=>("界".repeat(8191),"tail","commit"),
        "cjk8192-commit"=>("界".repeat(8192),"tail","commit"),
        _=>panic!("unknown case"),
    };
    let n=source.encode_utf16().count();
    let (initial,mark,p,edits)=match kind {
        "compose"|"earlier-mark"=>{
            source.push_str("ni");source.push_str(tail);
            let start=if kind=="earlier-mark" {n-2}else{n};
            ((n+2,n+2),Some((start,n+2)),
                [packet(n+1,n+1,Some((start,n+1)),n,n+2,"好"),
                 packet(n+2,n+2,Some((start,n+2)),n,n+1,"ni")],2)
        }
        "selection"=>{
            source.push_str(tail);
            ((n,n),None,[packet(n+1,n+1,None,0,0,""),
                         packet(n,n,None,0,0,"")],0)
        }
        "commit"|"far-selection"=>{
            source.push_str(tail);
            let (a,b)=if kind=="far-selection"{(1,1)}else{(n+1,n)};
            ((n,n),None,[packet(a,a,None,n,n,"Z"),packet(b,b,None,n,n+1,"")],2)
        }
        _=>unreachable!(),
    };
    Case{source,initial,initial_mark:mark,packets:p,edits,origin:n}
}
#[derive(PartialEq,Eq)]
struct View<'a>{
    text:&'a str,capacity:usize,selection:Range<usize>,reversed:bool,marked:Option<Range<usize>>,revision:u64,
}
trait Lane:Sized{
    fn create(text:String,selection:(usize,usize),mark:Option<(usize,usize)>)->Self;
    fn apply(&mut self,p:&str)->bool;
    fn view(&self)->View<'_>;
}
macro_rules! lane_impl {
    ($t:path) => {
        impl Lane for $t {
            fn create(text:String,selection:(usize,usize),mark:Option<(usize,usize)>)->Self{
                let mut d=Self::default();d.paste(text);
                d.select_utf16(selection.0,selection.1);
                d.marked=mark.map(|(a,b)|d.bytes(a.min(b)..a.max(b))).filter(|r|!r.is_empty());
                d
            }
            fn apply(&mut self,p:&str)->bool {self.apply_proxy_edit(TOKEN,p)}
            fn view(&self)->View<'_>{View{text:&self.text,capacity:self.text.capacity(),selection:self.selection.clone(),
                reversed:self.reversed,marked:self.marked.clone(),revision:self.text_revision()}}
        }
    };
}
lane_impl!(old::Draft);
lane_impl!(new::Draft);
fn construct<A:Lane>(name:&str)->(A,[String;2],u64,usize){
    let c=make(name);
    (A::create(c.source,c.initial,c.initial_mark),c.packets,c.edits,c.origin)
}
fn assert_same<A:Lane,B:Lane>(a:&A,b:&B){
    assert!(a.view()==b.view(),"old/new field or capacity mismatch");
}
fn parity(){
    for name in CASES {
        let (mut a,pa,edits,n)=construct::<old::Draft>(name);
        let (mut b,pb,eb,nb)=construct::<new::Draft>(name);
        assert!(pa==pb&&edits==eb&&n==nb);assert_same(&a,&b);
        let before=a.view().revision;
        for _ in 0..32{
            for (x,y)in pa.iter().zip(pb.iter()){
                assert!(a.apply(x));assert!(b.apply(y));assert_same(&a,&b);
            }
        }
        assert_eq!(a.view().revision,before+32*edits);
        assert!(a.view().text==make(name).source.as_str());
        println!("PARITY,{name},{n},{},{},{},{}",a.view().text.len(),a.view().capacity,
            a.view().revision,checksum(a.view()));
    }
    for kind in 0..3{
        let make_edge=|| {
            let prefix=match kind{0=>"aЯ🧪".repeat(4096),1=>"界".repeat(10000),_=>"🦀".repeat(9000)};
            prefix+"x😀y🦀z"
        };
        let sample=make_edge();
        let n=sample[..sample.len()-"x😀y🦀z".len()].encode_utf16().count();
        for (a,b,anchor,head,mark,text)in [
            (n+2,n+3,n+2,n+3,Some((n+1,n+2)),"X"), // outward surrogate
            (n+2,n+2,n+2,n+2,None,"!"), // forward-rounded old origin, fallback
            (n+3,n+4,n+3,n+3,Some((n,n+4)),"Y"), // earlier mark
            (n+3,n+4,1,n+3,None,"Y"), // earlier selection
            (n+3,n+4,usize::MAX,usize::MAX-1,None,"Y"), // clamping
            (n+3,n+4,n+3+1024,n+3+1024,None,"Y"),
            (n+3,n+4,n+3+1025,n+3+1025,None,"Y"),
            (n+3,n+4,n+4,n+4,None,"y"), // equal replacement
            (0,0,n+2,n+2,Some((n+1,n+3)),""), // selection only
            (0,sample.len(),1,1,None,"x"), // full/old-tail shortcut
        ]{
            let mut x=old::Draft::create(make_edge(),(n,n),None);
            let mut y=new::Draft::create(make_edge(),(n,n),None);
            let p=packet(anchor,head,mark,a,b,text);
            assert!(x.apply(&p)&&y.apply(&p));assert_same(&x,&y);
            for bad in ["8:1:1:0:0:0:0:Z","9:not-an-offset","9:1:1:0:0:2:1:x",
                "9:1:1:0:0:0:18446744073709551615:x"]{
                assert!(!x.apply(bad)&&!y.apply(bad));assert_same(&x,&y);
            }
        }
    }
    println!("EDGES,30,exact");
}
fn checksum(v:View<'_>)->u64{
    let mut x=14695981039346656037u64;
    let mut add=|b:u8|{x=(x^u64::from(b)).wrapping_mul(1099511628211)};
    for b in v.text.bytes(){add(b);}
    for n in [v.capacity as u64,v.selection.start as u64,v.selection.end as u64,
        v.reversed as u64,v.marked.as_ref().map_or(u64::MAX,|r|r.start as u64),
        v.marked.as_ref().map_or(u64::MAX,|r|r.end as u64),v.revision] {
        for b in n.to_le_bytes(){add(b);}
    }
    x
}
fn cpu_ns()->u64{
    std::fs::read_to_string("/proc/thread-self/schedstat").unwrap()
        .split_whitespace().next().unwrap().parse().unwrap()
}
#[inline(never)]
fn timed<A:Lane>(name:&str,rounds:usize)->(u64,u128,u64,usize,usize,usize){
    assert!(rounds>0);
    let (mut d,packets,edits,origin)=construct::<A>(name);
    let (mut reference,ref_packets,ref_edits,_)=construct::<old::Draft>(name);
    assert_eq!(edits,ref_edits);assert!(packets==ref_packets);
    // Same warm first pair on both lanes outside timer; separately parity
    // proved cold first mutation and actual field/capacity values.
    for p in &packets{assert!(d.apply(p));}
    for p in &ref_packets{assert!(reference.apply(p));}
    assert_same(&d,&reference);
    drop(reference);drop(ref_packets);
    let initial=d.view().revision;
    let c=cpu_ns();let t=Instant::now();
    for _ in 0..rounds{
        for p in &packets{assert!(black_box(&mut d).apply(black_box(p)));}
    }
    let wall=t.elapsed().as_nanos();let cpu=cpu_ns().checked_sub(c).unwrap();
    let (mut reference,ref_packets,_,_)=construct::<old::Draft>(name);
    for p in &ref_packets{assert!(reference.apply(p));}
    let got=d.view();let expected=reference.view();
    assert!(got.text==expected.text&&got.capacity==expected.capacity&&got.selection==expected.selection
        &&got.reversed==expected.reversed&&got.marked==expected.marked);
    assert_eq!(got.revision,initial+rounds as u64*edits);
    let n=got.text.len();let cap=got.capacity;let h=checksum(got);
    (cpu,wall,h,n,cap,origin)
}
fn main(){
    let args:Vec<_>=std::env::args().collect();
    match args.get(1).map(String::as_str){
        Some("parity")=>{assert_eq!(args.len(),2);parity();}
        Some("bench")=>{
            assert_eq!(args.len(),5);
            let name=&args[2];let variant=&args[3];let rounds=args[4].parse().unwrap();
            let (c,w,h,n,cap,origin)=match variant.as_str(){
                "old"=>timed::<old::Draft>(name,rounds),
                "new"=>timed::<new::Draft>(name,rounds),
                _=>panic!("variant"),
            };
            println!("BENCH,{name},{variant},{rounds},{},{c},{w},{h},{n},{cap},{origin}",2*rounds);
        }
        _=>panic!("mode"),
    }
}
