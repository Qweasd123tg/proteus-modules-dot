#![allow(dead_code)]
use std::{alloc::{GlobalAlloc, Layout, System}, cell::Cell};
struct Counted;
thread_local! {static COUNTER: Cell<Option<usize>> = const { Cell::new(None) };}
#[global_allocator] static ALLOC: Counted = Counted;
unsafe impl GlobalAlloc for Counted {
    unsafe fn alloc(&self, layout: Layout)->*mut u8 {
        let _ = COUNTER.try_with(|c| if let Some(n)=c.get(){c.set(Some(n+1));});
        unsafe { System.alloc(layout) }
    }
    unsafe fn dealloc(&self,p:*mut u8, layout:Layout){ unsafe { System.dealloc(p,layout) } }
}
fn count<R>(f:impl FnOnce()->R) ->(R,usize) {
    COUNTER.with(|c| c.set(Some(0)));
    let result=f();
    (result, COUNTER.with(|c| c.replace(None).unwrap()))
}
#[path="A/src/ui/chat/scroller/scrollbar/height_map.rs"] mod a;
#[path="B/src/ui/chat/scroller/scrollbar/height_map.rs"] mod b;

macro_rules! same {
    ($a:expr,$b:expr) => {{
        let (a,b)=(&$a,&$b); assert_eq!(a.span_count(),b.span_count());
        assert_eq!(a.total_rows(),b.total_rows());
        assert_eq!(a.revision(),b.revision()); assert_eq!(a.measured_rows(),b.measured_rows());
        assert_eq!(a.accounted_bytes(),b.accounted_bytes());
        assert_eq!(a.total_height().to_bits(),b.total_height().to_bits());
        for row in 0..=a.total_rows() {
            assert_eq!(a.lookup(row).map(|(x,c)|(x.to_bits(),c)),b.lookup(row).map(|(x,c)|(x.to_bits(),c)));
            assert_eq!(a.prefix(row).to_bits(),b.prefix(row).to_bits());
            assert_eq!(a.estimate(row).map(f64::to_bits),b.estimate(row).map(f64::to_bits));
            let probe=a.prefix(row)+a.estimate(row).unwrap_or(0.)*0.37;
            assert_eq!(a.target(probe).map(|(r,f)|(r,f.to_bits())),b.target(probe).map(|(r,f)|(r,f.to_bits())));
        }
        assert_eq!(a.cold_spans(a.total_rows()).into_iter().map(|s|(s.rows,s.kind,s.pixels.to_bits())).collect::<Vec<_>>(),
                   b.cold_spans(b.total_rows()).into_iter().map(|s|(s.rows,s.kind,s.pixels.to_bits())).collect::<Vec<_>>());
    }}
}
#[test]
fn mixed_operations_preserve_exact_coordinates_revisions_and_serializable_spans() {
    let (mut a,mut b)=(a::HeightMap::with_limit(100,27.3,140),b::HeightMap::with_limit(100,27.3,140));
    let mut random=2751331357_u64; let mut ops=0;
    for _ in 0..2500 {
        random=random.wrapping_mul(6364136223846793005).wrapping_add(1);
        let x=(random>>31) as usize; let y=(random>>21) as usize;
        let range=(x%168).min(y%168)..(x%168).max(y%168);
        match x%9 {
            0|1|2 => {let h=[0.,0.1,36.,27.3,122.49863][y%5]; assert_eq!(a.set(x%168,h),b.set(x%168,h));}
            3=>{a.invalidate(range.clone());b.invalidate(range);}
            4=>{a.invalidate_all();b.invalidate_all();}
            5=>{a.exclude_disk(range.clone());b.exclude_disk(range);}
            6=>{let prior=[0.1,7.04945,88.1,73.1343][y%4]; a.reset(x%168,prior); b.reset(x%168,prior);}
            7=>{assert_eq!(a.compact(range.clone(),x%35),b.compact(range,x%35));}
            _=>{a.resize(x%168);b.resize(x%168);}
        }
        same!(a,b); ops+=1;
    }
    eprintln!("mixed_ops={ops}");
}
#[test]
fn allocation_counts_for_coalescing_height_spans() {
    const N:usize=4096;
    // The setup expressions are expanded as method calls to allow both exact modules.
    macro_rules! pre {($m:expr, reset)=>{for i in 0..N { $m.set(i,if i%2==0{42.}else{47.}); }};
        ($m:expr, heights)=>{$m.set(0,61.);for i in 1..N {$m.set(i,61.);} for i in (0..N).step_by(2){$m.invalidate(i..i+1);}};
        ($m:expr, excluded)=>{for i in (0..N).step_by(2){$m.exclude_disk(i..i+1);}}; }
    macro_rules! verify {
        ($pre:ident,$op:ident($($param:expr),*)) => {{
            let (mut a,mut b)=(a::HeightMap::new(N,50.),b::HeightMap::new(N,50.));
            pre!(a,$pre); pre!(b,$pre); same!(a,b); assert_eq!(a.span_count(),N);
            let (_,x)=count(|| a.$op($($param),*)); let (_,y)=count(|| b.$op($($param),*));
            same!(a,b); assert_eq!(b.span_count(),1); assert!(y<x);
            eprintln!("{}: {x} -> {y} allocations",stringify!($op));
        }}
    }
    verify!(reset,reset(N,50.));
    verify!(heights,invalidate(0..N));
    verify!(heights,invalidate_all());
    verify!(excluded,exclude_disk(0..N));
}
