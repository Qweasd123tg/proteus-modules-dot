pub(super) fn bench_refining_query(){
    use std::hint::black_box;
    use std::time::Instant;
    use std::hash::{Hash,Hasher};
    let args:Vec<String>=std::env::args().collect();
    let scenario=&args[1];
    let n=args[2].parse::<usize>().unwrap();
    let payload=args[3].parse::<usize>().unwrap();
    let it=args[4].parse::<usize>().unwrap();
    let full=args.get(5).is_some_and(|s|s=="full");
    let entries=(0..n).map(|i| {
        let summary=if i%256==0 {"Fixed Unicode ΣΟΣ"} else if i%64==0 {"Fix other"} else {"Unrelated"};
        json!({"hash":format!("{i:040x}"),"short":format!("{i:07x}"),"summary":format!("{summary} {}", "original commit notes ".repeat(payload/22)), "author":"ALICE", "email":"a@example.test", "parents":[format!("{:040x}", i+1)]})
    }).collect::<Vec<_>>();
    let page=json!({"entries":entries});
    let (old,new)=match scenario.as_str() {
        "sparse"=>("fix","fixed unicode"),
        "zero"=>("never-match","never-match again"),
        "distinct"=>("fix","unrelated"),
        "dense"=>("original","original commit"),
        "unicode"=>("ΣΟΣ","ΣΟΣ original"),
        "small"=>("original","original commit"),
        "empty"=>("","fixed unicode"),
        _=>panic!("scenario"),
    };
    let mut elapsed=std::time::Duration::ZERO;
    let mut wire=None;
    for iteration in 0..it {
        let mut git=Git::default();
        git.graph.loaded=Some(Log::decode_page(&page,true));
        git.graph_query.set(old);
        let host=Host::default();
        let initial=git.prepare_graph_document(&host).unwrap();
        let mut mounted=None;
        let previous=if full {Some(fill(initial.finish(&mut git,None,false,None,&mut mounted)))} else {None};
        let now=Instant::now();
        git.graph_query.set(new);
        git.select_graph_hit(GraphHit::First);
        let result=git.prepare_graph_document(&host).unwrap();
        let result=if full {
            let root=fill(result.finish(&mut git,previous,true,None,&mut mounted));
            black_box(root)
        } else {
            if let GraphDocument::Ready {toolbar,..}=result {black_box(toolbar)} else {Value::Null}
        };
        elapsed+=now.elapsed();
        if iteration==0 {
            wire=Some(serde_json::to_vec(&result).unwrap());
        }
    }
    let wire=wire.unwrap();
    let mut hash=std::collections::hash_map::DefaultHasher::new();
    wire.hash(&mut hash);
    if let Ok(path)=std::env::var("OUTPUT_JSON"){std::fs::write(path,&wire).unwrap();}
    println!("scenario={scenario} n={n} payload={payload} full={full} wire={} hash={:016x}",wire.len(),hash.finish());
    println!("ns_per={:.0}",elapsed.as_nanos() as f64/it as f64);
}
