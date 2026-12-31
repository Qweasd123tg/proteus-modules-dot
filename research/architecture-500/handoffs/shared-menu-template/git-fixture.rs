fn main(){
    let n=8192;
    let entries=(0..n).map(|i|json!({"path":format!("src/file-{i:06}.rs"),"status":"modified","unstaged":true})).collect::<Vec<_>>();
    let mut git=Git::default();
    git.changes=Arc::new(json!({"repository":true,"entries":entries}));
    let host=Host::default();
    let before=Instant::now();
    let result=git.panel_projection(&host,"left");
    let projection=before.elapsed();
    let wire=serde_json::to_vec(&result).unwrap();
    println!("rows fixture={n} wire bytes={} projection_ns={}",wire.len(),projection.as_nanos());
    std::fs::write("/tmp/menu-research-git.json",wire).unwrap();
}
