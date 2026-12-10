#![allow(dead_code,unused_imports)]
#[path="fixture-A/src/tool_display/mod.rs"] mod a;
#[path="fixture-B/src/tool_display/mod.rs"] mod b;
use std::{hint::black_box, time::Instant};

fn compare(text:&str,caps:&[usize]) ->usize {
    for &cap in caps {
        assert_eq!(a::tested_single_line(text,cap),b::tested_single_line(text,cap),
          "cap={cap}, size={}, prefix={:?}",text.len(), text.chars().take(12).collect::<String>());
    }
    caps.len()
}
#[test]
fn parity_for_unicode_first_newline_and_whitespace_at_the_limit() {
    let alphabet=['Z',' ', '\r','\n','\t','\u{2028}','\u{a0}','\u{3000}','é','e','\u{301}','🙂','\0','\u{200d}'];
    let levels=[0,1,2,4,8,18,80,159,200,299,300,301,320,1024,usize::MAX];
    let mut checks=0;
    let mut random=510320352_u64;
    for n in 0..512 {
        let wave: String= (0..n).map(|_| {
            random=random.wrapping_mul(6364136223846793005).wrapping_add(1);
            alphabet[((random >>32) as usize)%alphabet.len()]
        }).collect();
        checks+=compare(&wave,&levels);
        checks+=compare(&format!("\n\t　{}🙂終\r\n{wave}","界".repeat(n)),&levels);
        checks+=compare(&format!("{}   \r\n\n{wave}", "я".repeat(n)),&levels);
        checks+=compare(&format!("{}\u{2028}é{wave}", "ਊ".repeat(n)),&levels);
    }
    for tail in ["\r\nTAIL","  \r\n","\t\nMORE", "𐍈","　字","  "," \n ", ""] {
        for n in 295..=305 {
            let text=format!("\n\t　{}{}{}","👩".repeat(n),tail," ".repeat(4096));
            checks+=compare(&text,&levels);
        }
    }
    assert_eq!(a::tested_single_line("abcdef",0),Some(String::new()));
    assert_eq!(a::tested_single_line(" \r\n\t",0),None);
    eprintln!("utf8_and_boundary_comparisons={checks}");
}
#[test]
fn long_single_line_is_bound_by_the_visible_prefix() {
    let n=16*1024*1024;
    let text=format!("  🌿{}","x".repeat(n));
    let old=a::tested_single_line(&text,300);
    let new=b::tested_single_line(&text,300);
    assert_eq!(old,new);
    assert_eq!(new.unwrap().chars().count(),300);
    fn elapsed(f:fn(&str,usize)->Option<String>,text:&str)->u128 {
        let start=Instant::now();
        for _ in 0..32 {black_box(f(black_box(text),black_box(300)));}
        start.elapsed().as_nanos()/32
    }
    let mut a=Vec::new(); let mut b=Vec::new();
    for i in 0..7 {
        if i%2==0 {
            a.push(elapsed(a::tested_single_line,&text));
            b.push(elapsed(b::tested_single_line,&text));
        } else {
            b.push(elapsed(b::tested_single_line,&text));
            a.push(elapsed(a::tested_single_line,&text));
        }
    }
    a.sort_unstable(); b.sort_unstable();
    eprintln!("16MiB_single_line_ns_per_call baseline={a:?} changed={b:?}; median={} -> {}",a[3],b[3]);
}
