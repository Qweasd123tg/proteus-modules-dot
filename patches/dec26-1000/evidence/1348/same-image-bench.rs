mod render_after;
fn main() {
    use std::hint::black_box;
    use std::time::Instant;
    use std::fmt::Write as _;
    let scenario=std::env::args().nth(1).unwrap_or("dense".into());
    let n=std::env::args().nth(2).unwrap_or("256".into()).parse::<usize>().unwrap();
    let frags=std::env::args().nth(3).unwrap_or("8".into()).parse::<usize>().unwrap();
    let pairs=std::env::args().nth(4).unwrap_or("11".into()).parse::<usize>().unwrap();
    let mut source=String::new();
    for i in 0..n {
        let label=if scenario=="dense" {i%8} else {i};
        writeln!(&mut source,"[ref-{label}]: <https://example.test/{i}/{}>", "p".repeat(80)).unwrap();
    }
    source.push_str("\nIntro [REF-2].\n\n```rust\nlet x = 0;\n```\n\nOld tail.");
    let old=Arc::new(Content { language:"text/markdown".into(),source:source.clone(),context:Value::Null,source_revision:None });
    source.push_str("\n\n");
    for i in 0..frags {
        if i>0 { source.push_str("\n\n```rust\nlet x = 1;\n```\n\n"); }
        match scenario.as_str() {
          "dense"=>writeln!(&mut source,"Evidence {i}: [ref-0] [ref-1] [ref-2] [ref-3] [ref-4] [ref-5] [ref-6] [ref-7].").unwrap(),
          "repeat"=>writeln!(&mut source,"Evidence {i}: [REF-2] and [missing].").unwrap(),
          "distinct"=>writeln!(&mut source,"Evidence {i}: [ref-{}] and [missing].",i%n).unwrap(),
          _=>panic!("scenario"),
        }
    }
    let input=Arc::new(Content { language:"text/markdown".into(),source,context:Value::Null,source_revision:None });
    macro_rules! phase {
        ($module:ident) => {{
            let mut d=$module::Document::default();
            black_box(d.render_shared(&old).unwrap());
            let now=Instant::now();
            black_box(d.render_shared(&input).unwrap());
            now.elapsed().as_nanos()
        }};
    }
    for i in 0..pairs {
        let (a,aa,b)=if i%2==0 {
            let a=phase!(render); let aa=phase!(render); let b=phase!(render_after);
            (a,aa,b)
        } else {
            let b=phase!(render_after); let aa=phase!(render); let a=phase!(render);
            (a,aa,b)
        };
        println!("{scenario},{n},{frags},{i},{a},{aa},{b}");
    }
}
