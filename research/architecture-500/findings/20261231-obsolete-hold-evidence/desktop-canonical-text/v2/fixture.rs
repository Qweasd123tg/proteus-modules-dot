//! Exact old/new unpublished proteus-diff parser modules, old/new product
//! presentation expressions and helpers, pinned GPUI SharedString.
//! Counting allocator below is harness-only, not product code.
#![allow(dead_code)]
use std::{borrow::Cow,hint::black_box,sync::Arc,time::Instant};
use gpui_shared_string::SharedString;
#[path="before/crates/diff/src/lib.rs"] mod old_diff;
#[path="after/crates/diff/src/lib.rs"] mod new_diff;
mod old_projection;
mod new_projection;

#[cfg(count_alloc)]
mod allocation {
    use std::{alloc::{GlobalAlloc,Layout,System},sync::atomic::{AtomicU64,Ordering::Relaxed}};
    pub struct Counter;
    static CALLS:AtomicU64=AtomicU64::new(0);
    static ALLOC:AtomicU64=AtomicU64::new(0);
    static FREE:AtomicU64=AtomicU64::new(0);
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self,l:Layout)->*mut u8 {
            let p=unsafe{System.alloc(l)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(l.size() as u64,Relaxed);}
            p
        }
        unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8 {
            let p=unsafe{System.alloc_zeroed(l)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(l.size() as u64,Relaxed);}
            p
        }
        unsafe fn dealloc(&self,p:*mut u8,l:Layout) {
            FREE.fetch_add(l.size() as u64,Relaxed);unsafe{System.dealloc(p,l)}
        }
        unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {
            let p=unsafe{System.realloc(p,l,n)};
            if !p.is_null(){CALLS.fetch_add(1,Relaxed);ALLOC.fetch_add(n as u64,Relaxed);FREE.fetch_add(l.size() as u64,Relaxed);}
            p
        }
    }
    #[global_allocator] static GLOBAL:Counter=Counter;
    pub fn snapshot()->[u64;3]{[CALLS.load(Relaxed),ALLOC.load(Relaxed),FREE.load(Relaxed)]}
    pub fn delta(before:[u64;3])->[u64;3]{let now=snapshot();std::array::from_fn(|i|now[i]-before[i])}
}
fn patch(rows:&[String],no_newline:bool)->String{
    let mut p=format!("diff --git a/sample.txt b/sample.txt\n--- a/sample.txt\n+++ b/sample.txt\n@@ -0,0 +1,{} @@\n",rows.len());
    for row in rows{p.push('+');p.push_str(row);p.push('\n');}
    if no_newline {p.push_str("\\ No newline at end of file\n");}
    p
}
fn compare(a:&[old_diff::File],b:&[new_diff::File])->usize{
    assert_eq!(a.len(),b.len());let mut n=0;
    for (a,b) in a.iter().zip(b){
        assert_eq!((&a.path,&a.old_path,&a.status,a.added,a.removed,a.patch.as_str()),(&b.path,&b.old_path,&b.status,b.added,b.removed,b.patch.as_str()));
        assert_eq!(a.lines.len(),b.lines.len());
        assert_eq!(a.syntax_rows().map(|row|row.map(|(i,_)|i)).collect::<Vec<_>>(),b.syntax_rows().map(|row|row.map(|(i,_)|i)).collect::<Vec<_>>());
        for (i,(a_line,b_line)) in a.lines.iter().zip(&b.lines).enumerate(){
            assert_eq!(format!("{:?}",a_line.kind),format!("{:?}",b_line.kind));
            assert_eq!((a_line.text.as_str(),a_line.old,a_line.new,a_line.no_newline,a.parsed_index(i)),(b_line.text.as_str(),b_line.old,b_line.new,b_line.no_newline,b.parsed_index(i)));
            let expected=old_projection::display_text(a_line);let actual=new_projection::display_text(&b_line.text);
            assert_eq!(expected,actual);
            assert_eq!(old_projection::raw_display_text(a_line),new_projection::raw_display_text(&b_line.text));
            assert_eq!(old_projection::width_text(a_line),new_projection::width_text(b_line));
            assert_eq!(b_line.text.shared_bytes().is_some(), b_line.text.len() >= 4096);
            if let Some(owner)=b_line.text.shared_bytes(){
                assert_eq!(owner.as_ptr(),new_projection::raw_display_text(&b_line.text).as_ptr());
                if !b_line.text.contains('\t') {
                    assert_eq!(owner.as_ptr(),actual.as_ptr());
                    assert_eq!(b_line.text.as_ptr(),actual.as_ptr());
                } else {
                    assert_ne!(owner.as_ptr(),actual.as_ptr());
                }
            }
            n+=1;
        }
    }n
}
fn parity(){
    assert!(std::mem::size_of::<new_diff::LineText>()<=std::mem::size_of::<String>());
    assert!(std::mem::size_of::<new_diff::Line>()<=std::mem::size_of::<old_diff::Line>());
    let mut rows=vec!["".to_owned(),"short".to_owned(),"начало\t🦀".to_owned()," ".repeat(4097)];
    for n in [0,23,24,25,63,1023,4095,4096,4097,16_384,262_144]{
        rows.push("x".repeat(n));
        rows.push(format!("x{}\t","a".repeat(n)));
        rows.push(format!("\t{}","x".repeat(n)));
        rows.push("🦀".repeat(n/4));
        rows.push("e\u{301}".repeat(n/3));
    }
    let mut checks=0;
    for row in &rows{for no_nl in [false,true]{
        let input=Arc::new(patch(std::slice::from_ref(row),no_nl));
        checks+=compare(&old_diff::parse(&input,&[]),&new_diff::parse(&input,&[]));
        checks+=compare(&old_diff::parse_shared(&input,&[]),&new_diff::parse_shared(&input,&[]));
    }}
    for input in [
        "*** Begin Patch\n*** Add File: a.txt\n+first\n*** Update File: old\n@@\n context\n-before\n+after\n*** End Patch".to_owned(),
        "diff --git a/a b/a\nBinary files a/a and b/a differ\n".to_owned(),
        "diff --git a/x b/x\r\n--- a/x\r\n+++ b/x\r\n@@ -1,2 +1,2 @@\r\n line\r\n-old\r\n+new\r\n".to_owned(),
        "diff --git a/a b/a\ncopy from source\ncopy to dest\n".to_owned(),
        std::fs::read_to_string("git-fixture.patch").unwrap(),
    ]{
        let old_info=[old_diff::FileInfo{path:"metadata.bin".to_owned(),status:"modified".to_owned(),message:Some("binary".to_owned())}];
        let new_info=[new_diff::FileInfo{path:"metadata.bin".to_owned(),status:"modified".to_owned(),message:Some("binary".to_owned())}];
        checks+=compare(&old_diff::parse(&input,&old_info),&new_diff::parse(&input,&new_info));
    }
    let mut seed=0x5678_1357_u64;
    for count in [1,2,16,100,512]{
        for _ in 0..40{
            let mut rows=Vec::with_capacity(count);
            for _ in 0..count{
                seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1);
                let row=match seed&7{0=>"".to_owned(),1=>"🦀".repeat((seed as usize>>9)%1400),2=>"\t".repeat((seed as usize>>10)%256),_=>format!("{}-{}","x".repeat((seed as usize>>8)%64),seed)};
                rows.push(row);
            }
            let p=patch(&rows,seed&8!=0);
            checks+=compare(&old_diff::parse(&p,&[]),&new_diff::parse(&p,&[]));
        }
    }
    println!("PARITY,{checks},old_line={},new_line={},string={},line_text={}",std::mem::size_of::<old_diff::Line>(),std::mem::size_of::<new_diff::Line>(),std::mem::size_of::<String>(),std::mem::size_of::<new_diff::LineText>());
}
fn sched()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn timed(n:usize,f:impl Fn()->u64)->(u64,u128,u64){
    let start=sched();let wall=Instant::now();let mut d=0;
    for _ in 0..n{d+=black_box(f());}
    let wall=wall.elapsed().as_nanos();(sched()-start,wall,black_box(d))
}
fn measure(label:&str,phase:&str,n:usize,old:impl Fn()->u64,new:impl Fn()->u64){
    assert_eq!(old(),new());
    #[cfg(count_alloc)]{
        let before=allocation::snapshot();let a=old();let ac=allocation::delta(before);
        let before=allocation::snapshot();let b=new();let bc=allocation::delta(before);
        assert_eq!(a,b);
        println!("COUNT,{label},{phase},{},{},{},{},{},{},{}",ac[0],ac[1],ac[2],bc[0],bc[1],bc[2],a);
    }
    #[cfg(not(count_alloc))]{
        for pair in 0..9{
            let(a,b,a2)=if pair%2==0{(timed(n,&old),timed(n,&new),timed(n,&old))}else{let b=timed(n,&new);(timed(n,&old),b,timed(n,&old))};
            assert_eq!(a.2,b.2);assert_eq!(a.2,a2.2);
            println!("TIME,{label},{phase},{n},{pair},{},{},{},{},{},{},{}",a.0,b.0,a2.0,a.1,b.1,a2.1,a.2);
        }
    }
}
fn main(){
    let wanted=std::env::args().nth(1).unwrap_or_else(||"all".into());
    if wanted=="parity"{parity();return;}
    let cases=[
        ("tiny",patch(&["short".to_owned()],false),300000usize,400000usize),
        ("ordinary-512",patch(&(0..512).map(|i|format!("let x_{} = {};",i,i*17)).collect::<Vec<_>>(),false),1500,3000),
        ("ordinary-mixed",patch(&(0..512).map(|i|if i%4==0{"".into()}else if i%3==0{"\t🦀 = 12;".into()}else{format!("let x_{i}=123;")}).collect::<Vec<_>>(),false),1500,3000),
        ("blank-4096",patch(&vec!["".into();4096],false),150,300),
        ("threshold-4095",patch(&["x".repeat(4095)],false),10000,50000),
        ("threshold-4096",patch(&["x".repeat(4096)],false),10000,50000),
        ("unicode-64k",patch(&["🦀".repeat(16*1024)],false),1200,3000),
        ("git-256k",std::fs::read_to_string("git-fixture.patch").unwrap(),512,2500),
        ("tab-late-256k",patch(&[format!("{}\t","x".repeat(256*1024-1))],false),512,1500),
        ("tab-early-256k",patch(&[format!("\t{}","x".repeat(256*1024-1))],false),512,1500),
        ("tab-heavy-64k",patch(&["\t".repeat(64*1024)],false),1200,1500),
        ("threshold-tabbed",patch(&[format!("{}\t","x".repeat(4095))],false),10000,50000),
        ("newline-256k",patch(&["x".repeat(256*1024)],true),512,2500),
    ];
    for(label,p,parse_n,show_n)in cases{
        if wanted!="all"&&wanted!=label{continue;}
        let p=Arc::new(p);
        let a=old_diff::parse_shared(&p,&[]);let b=new_diff::parse_shared(&p,&[]);
        compare(&a,&b);
        let old_parse=||{let f=old_diff::parse_shared(black_box(&p),&[]);black_box(&f);black_box(f.iter().map(|f|f.lines.len()).sum::<usize>() as u64)};
        let new_parse=||{let f=new_diff::parse_shared(black_box(&p),&[]);black_box(&f);black_box(f.iter().map(|f|f.lines.len()).sum::<usize>() as u64)};
        measure(label,"parse_document",parse_n,old_parse,new_parse);
        // All rows in small cases; a typical visible slice in many-line files.
        let oa=&a[0].lines[..a[0].lines.len().min(32)];
        let nb=&b[0].lines[..b[0].lines.len().min(32)];
        let old_show=||black_box(oa).iter().map(|l|black_box(old_projection::display_text(l)).len() as u64).sum();
        let new_show=||black_box(nb).iter().map(|l|black_box(new_projection::display_text(&l.text)).len() as u64).sum();
        measure(label,"paint_text",show_n,old_show,new_show);
        let old_width=||black_box(oa).iter().map(|l|black_box(old_projection::width_text(l)).len() as u64).sum();
        let new_width=||black_box(nb).iter().map(|l|black_box(new_projection::width_text(l)).len() as u64).sum();
        measure(label,"width_text",show_n,old_width,new_width);
        #[cfg(count_alloc)]{
            let before=allocation::snapshot();
            let af=old_diff::parse_shared(&p,&[]);
            let shown:Vec<_>=af[0].lines.iter().map(old_projection::display_text).collect();
            let ac=allocation::delta(before);
            let old_digest=black_box(shown.iter().map(|s|s.len()).sum::<usize>());
            drop(shown);drop(af);
            let before=allocation::snapshot();
            let bf=new_diff::parse_shared(&p,&[]);
            let shown:Vec<_>=bf[0].lines.iter().map(|l|new_projection::display_text(&l.text)).collect();
            let bc=allocation::delta(before);
            assert_eq!(old_digest,black_box(shown.iter().map(|s|s.len()).sum::<usize>()));
            println!("RETAIN,{label},{},{},{},{},{},{}",ac[0],ac[1],ac[2],bc[0],bc[1],bc[2]);
        }
    }
}
