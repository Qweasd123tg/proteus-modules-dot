fn main() {
    use std::hint::black_box;
    use std::time::Instant;
    use std::hash::{Hash,Hasher};
    let args:Vec<String>=std::env::args().collect();
    let scenario=&args[1];
    let paragraphs=args[2].parse::<usize>().unwrap();
    let words=args[3].parse::<usize>().unwrap();
    let iterations=args[4].parse::<usize>().unwrap();
    let warm=args.get(5).is_some_and(|v|v=="warm");
    let paragraph=|i: usize| {
        let padding="The measured result подтверждает вывод. ".repeat(words);
        match scenario.as_str(){
            "math"|"single"=>format!("Explanation {i}. {padding} Formula $x^2$ and $\\frac{{1}}{{2}} + \\alpha$ verified."),
            "sparse"=>if i%4==0 {format!("Explanation {i}. {padding} Formula $x^2$ verified.")}else{format!("Explanation {i}. {padding} Result confirmed.")},
            "mixed"=>if i%3==0 {format!("Explanation {i}. {padding} Formula **$x^2$** has [context](/source).")}else{format!("Explanation {i}. {padding} Formula $x^2$ verified.")},
            "rich"=>format!("Explanation {i}. {padding} See **details** and [evidence](/source)."),
            "plain"=>format!("Explanation {i}. {padding} Result confirmed."),
            "unmatched"=>if i%4==0 {format!("Explanation {i}. {padding} Price $100 and incomplete.")}else{format!("Explanation {i}. {padding} Formula $x^2$ verified.")},
            _=>panic!("scenario"),
        }
    };
    let join=|n| (0..n).map(paragraph).collect::<Vec<_>>().join(if scenario=="single"{" "}else{"\n\n"});
    let input=|source:String|Arc::new(Content{language:"text/markdown".into(),source,context:serde_json::json!({"languages":["latex"]}),source_revision:None});
    let new=input(join(paragraphs));
    let old=warm.then(||input(join(paragraphs.saturating_sub(4))));
    let mut elapsed=std::time::Duration::ZERO;
    let mut output=None;
    for i in 0..iterations{
        let mut d=render::Document::default();
        if let Some(old)=&old {black_box(d.render_shared(old).unwrap());}
        let start=Instant::now();
        let root=d.render_shared(black_box(&new)).unwrap();
        black_box(&root);
        elapsed+=start.elapsed();
        if i==0{output=Some(serde_json::to_vec(&root).unwrap());}
    }
    let wire=output.unwrap();
    let tree:Value=serde_json::from_slice(&wire).unwrap();
    let children=tree["children"].as_array().unwrap();
    let slots=children.iter().map(|c|c["inlines"].as_array().map_or(0,Vec::len)).sum::<usize>();
    let mut hash=std::collections::hash_map::DefaultHasher::new();
    wire.hash(&mut hash);
    if let Ok(path)=std::env::var("OUTPUT_JSON"){std::fs::write(path,&wire).unwrap();}
    println!("scenario={scenario} paragraphs={paragraphs} source={} children={} slots={slots} wire={} warm={warm} hash={:016x}",new.source.len(),children.len(),wire.len(),hash.finish());
    println!("ns_per={:.0}",elapsed.as_nanos() as f64 / iterations as f64);
}
