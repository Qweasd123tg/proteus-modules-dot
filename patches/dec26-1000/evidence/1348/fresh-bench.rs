fn main() {
    use std::hint::black_box;
    use std::time::Instant;
    use std::hash::{Hash, Hasher};
    let args: Vec<String> = std::env::args().collect();
    let scenario = args.get(1).map(String::as_str).unwrap_or("repeat");
    let defs: usize = args.get(2).map(|s| s.parse().unwrap()).unwrap_or(512);
    let frags: usize = args.get(3).map(|s| s.parse().unwrap()).unwrap_or(32);
    let iters: usize = args.get(4).map(|s| s.parse().unwrap()).unwrap_or(3);
    let mut source = String::new();
    for n in 0..defs {
        use std::fmt::Write as _;
        let label = if scenario == "dense" {n%8} else {n};
        writeln!(&mut source, "[ref-{label}]: <https://example.test/{n}/{}>", "p".repeat(80)).unwrap();
    }
    source.push('\n');
    for n in 0..frags {
        use std::fmt::Write as _;
        if n > 0 { source.push_str("\n\n```rust\nlet x = 1;\n```\n\n"); }
        match scenario {
            "repeat" => writeln!(&mut source,"Evidence {n}: [REF-2] and [missing].").unwrap(),
            "alternating" => writeln!(&mut source,"Evidence {n}: [ref-{}] and [missing].",n%2+2).unwrap(),
            "distinct" => writeln!(&mut source,"Evidence {n}: [ref-{}] and [missing].",n%defs).unwrap(),
            "dense" => writeln!(&mut source,"Evidence {n}: [ref-0] [ref-1] [ref-2] [ref-3] [ref-4] [ref-5] [ref-6] [ref-7].").unwrap(),
            "plain" => writeln!(&mut source,"Evidence {n}: ordinary text.").unwrap(),
            _ => panic!("scenario"),
        }
    }
    let input=Arc::new(Content { language:"text/markdown".into(),source,context:Value::Null,source_revision:None });
    let mut document = render::Document::default();
    let root = document.render_shared(&input).unwrap();
    let encoded = serde_json::to_vec(&root).unwrap();
    let mut hash = std::collections::hash_map::DefaultHasher::new();
    encoded.hash(&mut hash);
    let tree: Value=serde_json::from_slice(&encoded).unwrap();
    let children=tree["children"].as_array().unwrap().len();
    println!("scenario={scenario} definitions={defs} fragments={frags} source={} wire={} children={} hash={:016x}",input.source.len(),encoded.len(),children,hash.finish());
    if let Ok(path) = std::env::var("OUTPUT_JSON") { std::fs::write(path, &encoded).unwrap(); }
    let now=Instant::now();
    for _ in 0..iters {
        let root = render::Document::default().render_shared(black_box(&input)).unwrap();
        black_box(root);
    }
    println!("ns_per={:.0}",now.elapsed().as_nanos() as f64 / iters as f64);
}
