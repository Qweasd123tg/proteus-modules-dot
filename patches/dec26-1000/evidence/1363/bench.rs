pub(super) fn bench_history_horizon(){
    use std::{hint::black_box,hash::{Hash,Hasher},time::Instant};
    let args:Vec<String>=std::env::args().collect();
    let scenario=&args[1];
    let n=args[2].parse::<usize>().unwrap();
    let it=args[3].parse::<usize>().unwrap();
    let rounds=args[4].parse::<usize>().unwrap();
    let mut elapsed=std::time::Duration::ZERO;
    let now=history::now();
    let entries=(0..n).map(|i|{
        let time= match scenario.as_str(){
            "old"=>Some(1_000_000_000.0 + (i%1024) as f64*60.),
            "recent"=>Some(now-20.0-(i%10) as f64*0.1),
            "mixed"=>if i%17==0 {None}else{Some(1_400_000_000.0+(i%513) as f64*60.)},
            "missing"=>None,
            _=>panic!("scenario")
        };
        json!({"hash":format!("{i:040x}"),"short":format!("{i:07x}"),"summary":format!("Commit {i}: actual history row"),"author":"ALICE", "time":time})
    }).collect::<Vec<_>>();
    let page=json!({"entries":entries});
    let mut wire=None;
    for _ in 0..rounds{
        let mut git=Git::default();
        git.log.loaded=Some(crate::history_data::Log::decode_page(&page,false));
        git.changes=Arc::new(json!({"repository":true,"entries":[]}));
        git.edit_panel("left",|panel| panel.history=true);
        let host=Host::default();
        let cold_start=Instant::now();
        let first=git.panel_projection(&host,"left");
        if it==0 {
            elapsed+=cold_start.elapsed();
            if wire.is_none() {wire=Some(serde_json::to_vec(&first).unwrap());}
            continue;
        }
        // Keep mounted rows alive as the real SDK root does.
        let start=Instant::now();
        let mut current=None;
        for _ in 0..it {
            let next=git.panel_projection(&host,"left");
            black_box(&next);
            current=Some(next);
        }
        elapsed+=start.elapsed();
        black_box(&first);
        if wire.is_none() {
            wire=Some(serde_json::to_vec(&current.unwrap()).unwrap());
        }
    }
    let wire=wire.unwrap();
    let mut hash=std::collections::hash_map::DefaultHasher::new();wire.hash(&mut hash);
    if let Ok(path)=std::env::var("OUTPUT_JSON"){std::fs::write(path,&wire).unwrap();}
    println!("scenario={scenario} rows={n} repeats={it} wire={} hash={:016x}",wire.len(),hash.finish());
    println!("ns_per={:.0}",elapsed.as_nanos() as f64/it.max(1) as f64/rounds as f64);
}
