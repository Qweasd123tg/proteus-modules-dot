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
    let iterations=args[3].parse::<usize>().unwrap();
    let listing=json!({"workspace_path":"/work/project","entries":std::iter::once(json!({"name":"src","path":"src","kind":"directory"})).chain((0..n).map(|i|{
        let name=format!("file-{i:06}.rs");
        json!({"name":name,"path":name,"kind":"file"})
    })).collect::<Vec<_>>()});
    let dirty=scenario!="clean";
    let status=|value:&str| Arc::new(json!({"repository":true,"entries":if dirty{
        vec![json!({"path":"src/main.rs","status":value}),json!({"path":format!("file-{:06}.rs",n/2),"status":value})]
    }else{Vec::new()}}));
    let initial=status("modified");
    let changed=status("deleted");
    let clear=Arc::new(json!({"repository":true,"entries":[]}));
    let root=Rc::new(tree::Listing::parse(&listing));
    let empty=Rc::new(tree::Listing::default());
    let mut files=Files::default();
    let mut host=Host::default();
    let mut load=Fixture{root,empty};
    let now=Instant::now();
    files.refresh_with(now, |_|Ok(initial.clone()));
    let initial_root=files.panel_inputs(&host,"left",&mut load).unwrap();
    files.panel_root("left",initial_root,false).unwrap();
    let warmed=files.panel_inputs(&host,"left",&mut load).unwrap();
    let mounted=files.panel_root("left",warmed,false).unwrap();
    assert!(files.project.stable_layout().is_some());
    let mut elapsed=Duration::ZERO;
    let mut output=None;
    let mut last_root=Some(mounted);
    for i in 0..iterations {
        if scenario=="focus" || scenario=="clean"{
            host.active_document=Some(json!(format!("file-{:06}.rs", i%n)));
        }
        let start=Instant::now();
        files.project.continue_expansion(&mut load);
        if scenario=="changed"{
            // Git-only receipt while directory layout remains quiescent.
            files.git.apply_snapshot(if i%2==0 {&changed}else{&initial});
        }else if scenario=="clear"{
            files.git.apply_snapshot(if i%2==0{&clear}else{&initial});
        }else{
            files.refresh_with(now+Duration::from_millis(1), |_|panic!("status poll shouldn't be due"));
        }
        let inputs=files.panel_inputs(&host,"left",&mut load).unwrap();
        let result=files.panel_root("left",inputs,scenario=="idle");
        if let Some(root)=result {last_root=Some(root);}
        black_box(&last_root);
        elapsed+=start.elapsed();
    }
    output=last_root;
    let wire=serde_json::to_vec(&*output.unwrap()).unwrap();
    let mut hash=std::collections::hash_map::DefaultHasher::new(); wire.hash(&mut hash);
    if let Ok(path)=std::env::var("OUTPUT_JSON"){std::fs::write(path,&wire).unwrap();}
    println!("scenario={scenario} rows={n} dirty={dirty} wire={} hash={:016x}",wire.len(),hash.finish());
    println!("ns_per={:.0}",elapsed.as_nanos() as f64 / iterations as f64);
}
