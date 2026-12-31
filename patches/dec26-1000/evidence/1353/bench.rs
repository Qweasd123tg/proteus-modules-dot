fn main(){
    use std::{hint::black_box, hash::{Hash,Hasher}};
    struct Fixture{root:Rc<tree::Listing>, empty:Rc<tree::Listing>}
    impl tree::Loader for Fixture {
        fn listing(&mut self,path:&str,_:Option<&Rc<tree::Listing>>)->Result<Rc<tree::Listing>>{
            Ok(if path.is_empty(){self.root.clone()}else{self.empty.clone()})
        }
    }
    let args:Vec<String>=std::env::args().collect();
    let scenario=&args[1];
    let n=args[2].parse::<usize>().unwrap();
    let groups=args[3].parse::<usize>().unwrap();
    let iters=args[4].parse::<usize>().unwrap();
    let entries=(0..n).map(|i|{
        let status=if scenario=="demotion"&&i==0 {"conflict"}else{"modified"};
        json!({"path":format!("group-{}/internal/project-{i:06}/deep/nested/file.rs",i%groups),"status":status})
    }).collect::<Vec<_>>();
    let before=Arc::new(json!({"repository":true,"entries":entries}));
    let mut after=(*before).clone();
    match scenario.as_str(){
        "promotion"=>after["entries"][0]["status"]=json!("conflict"),
        "demotion"=>after["entries"][0]["status"]=json!("modified"),
        "all"=>for e in after["entries"].as_array_mut().unwrap(){e["status"]=json!("deleted");},
        "added"=>after["entries"].as_array_mut().unwrap().push(json!({"path":"group-0/new/subtree/nested/file.rs","status":"conflict"})),
        "removed"=>{after["entries"].as_array_mut().unwrap().remove(0);},
        "same"=>{},
        _=>panic!("scenario")
    }
    let after=Arc::new(after);
    let listing=json!({"workspace_path":"/work/proj","entries":(0..groups).map(|i|{
        let name=format!("group-{i}");
        json!({"path":name,"name":name,"kind":"directory"})
    }).collect::<Vec<_>>()});
    let root=Rc::new(tree::Listing::parse(&listing));
    let empty=Rc::new(tree::Listing::default());
    let mut elapsed=Duration::ZERO;
    let mut wire=None;
    for i in 0..iters {
        let mut files=Files::default();
        let host=Host::default();
        let mut load=Fixture{root:root.clone(),empty:empty.clone()};
        let now=Instant::now();
        files.refresh_with(now, |_|Ok(before.clone()));
        let initial=files.panel_inputs(&host,"left",&mut load).unwrap();
        let previous=files.panel_root("left",initial,false).unwrap();
        let start=Instant::now();
        files.refresh_with(now+POLL, |_|Ok(after.clone()));
        let inputs=files.panel_inputs(&host,"left",&mut load).unwrap();
        let next=files.panel_root("left",inputs,true);
        let current=next.unwrap_or(previous);
        black_box(&current);
        elapsed+=start.elapsed();
        if i==0 {wire=Some(serde_json::to_vec(&*current).unwrap());}
    }
    let wire=wire.unwrap(); let mut hash=std::collections::hash_map::DefaultHasher::new();
    wire.hash(&mut hash);
    if let Ok(path)=std::env::var("OUTPUT_JSON"){std::fs::write(path,&wire).unwrap();}
    println!("scenario={scenario} paths={n} visible={groups} wire={} hash={:016x}",wire.len(),hash.finish());
    println!("ns_per={:.0}",elapsed.as_nanos() as f64/iters as f64);
}
