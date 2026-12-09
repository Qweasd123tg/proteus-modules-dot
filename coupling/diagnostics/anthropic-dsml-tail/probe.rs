#![allow(dead_code)]
use std::hint::black_box;
use std::time::Instant;
const A: &str = "<｜｜DSML｜｜tool_calls>";
const Z: &str = "</｜｜DSML｜｜tool_calls>";
const O: &str = "<｜｜DSML｜｜";
const C: &str = "</｜｜DSML｜｜";
const MARKERS: &[&str] = &[A, Z, O, C];
macro_rules! wrapper {
    ($m:ident, $f:expr) => {
        mod $m {
            include!($f);
            pub fn tail(s: &str, markers: &[&str]) -> usize { longest_marker_suffix_len(s, markers) }
            pub fn stream(chunks: &[&str]) -> Vec<String> {
                let mut f=DsmlStreamFilter::default();
                chunks.iter().map(|s| f.filter((*s).into())).chain(std::iter::empty()).collect::<Vec<_>>()
                    .into_iter().chain([f.finish()]).collect()
            }
        }
    };
}
wrapper!(old, "baseline.rs");
wrapper!(new, "work/model/model-pack/src/adapters/anthropic/sanitize.rs");

fn oracle(s: &str, markers: &[&str]) -> usize {
    s.char_indices().map(|(i,_)| &s[i..]).find(|sf| markers.iter().any(|m| m.len() > sf.len() && m.starts_with(*sf))).map_or(0, str::len)
}
fn ck(s: &str, n:&mut usize) {
    for markers in [MARKERS, &[Z][..]] {
        let want=oracle(s,markers);assert_eq!(old::tail(s,markers),want,"old {s:?}");
        assert_eq!(new::tail(s,markers),want,"new {s:?}");*n+=1;
    }
}
fn main() {
    let mut cases=0; let prefixes=["","<<","<<🚀>","unrelated｜｜","до 𐍈<","long regular text"];
    for pref in prefixes {
        for marker in MARKERS {
            for (i,_) in marker.char_indices().chain([(marker.len(),' ')]) {
                for tail in ["","x","🚀","<","</",">","中"] {
                    ck(&format!("{pref}{}{tail}", &marker[..i]), &mut cases)
                }
            }
        }
    }
    let alphabet=["<","/","｜","D","S","M","L",">","🌍","\u{202f}"];
    let mut x=71u64;
    for len in 0..130 {
        for _ in 0..83 {
            let mut s=String::new();
            for _ in 0..len { x=x.wrapping_mul(6364136223846793005).wrapping_add(1);s.push_str(alphabet[(x>>32) as usize%alphabet.len()]) }
            ck(&s,&mut cases);
        }
    }
    let plain="<p>🌍</p>｜"; let multi=format!("a{A}desc{Z}ב{O}invoke{sep}ok{C}invoke>z <𐍈",sep=">");
    let truncated=format!("x{A}secret"); let mixed=format!("1{A}omit{Z}2{A}more{Z}3");
    let mut streams=0;
    for (source,expected) in [(plain,plain),(multi.as_str(),"aבokz <𐍈"),(mixed.as_str(),"123"),(truncated.as_str(),"x"),("pending </｜｜","pending "),("A <<<>｜末","A <<<>｜末"),("edge <","edge <")] {
        let bounds:Vec<usize>=source.char_indices().map(|(i,_)|i).chain([source.len()]).collect();
        for &i in &bounds {for &j in &bounds {if j<i {continue}; let data=[&source[..i],&source[i..j],&source[j..]];
            let a=old::stream(&data);let b=new::stream(&data);assert_eq!(a,b,"event divergence {source:?} {i},{j}");assert_eq!(b.concat(),expected);streams+=1;}}
    }
    println!("tail triples (baseline/candidate/independent oracle): {cases}; complete stream per-event A/B runs: {streams}");
    let items=["plain code <> | <","visible tail </｜｜DS","prior<marker then <｜｜","miss 🌍 <｜｜DSML｜x","go<｜｜DSML｜｜tool_cal", "long no marker tail ".repeat(100).leak()];
    fn run(f:fn(&str,&[&str])->usize,items:&[&str])->u128 {let st=Instant::now();let mut sum=0;for _ in 0..60000 {for v in items {sum+=f(black_box(v),black_box(MARKERS));}}black_box(sum);st.elapsed().as_micros()}
    let mut a=vec![];let mut b=vec![]; for round in 0..7 {if round%2==0 {a.push(run(old::tail,&items));b.push(run(new::tail,&items));} else {b.push(run(new::tail,&items));a.push(run(old::tail,&items));}}
    println!("isolated tail microseconds per 360000 A={a:?} B={b:?}"); a.sort();b.sort();println!("medians {}/{} us",a[3],b[3]);
}
