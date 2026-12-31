include!("types.rs");
use std::hint::black_box;
use std::time::Instant;

#[inline(never)]
fn old(state: &Arc<VisualConfig>) -> Arc<VisualWrite> {
    Arc::new(VisualWrite {path:"/tmp/appearance.json".into(),value:(**state).clone(),agent:Some("/tmp/config.json".into())})
}
#[inline(never)]
fn new(state: &Arc<VisualConfig>) -> Arc<NewVisualWrite> {
    Arc::new(NewVisualWrite {path:"/tmp/appearance.json".into(),value:Arc::clone(state),agent:Some("/tmp/config.json".into())})
}
fn fixture(packages:usize,rows:usize)->Arc<VisualConfig>{
    let mut v=VisualConfig::default();
    for p in 0..packages {
        let mut settings=Map::new();
        let mut hidden_efforts=Map::new();
        let mut order=Vec::new();
        for i in 0..rows {
            let id=format!("provider/model-{i:04}-version-2026-12");
            order.push(Value::String(id.clone()));
            hidden_efforts.insert(id,serde_json::json!(["low","medium","xhigh"]));
        }
        settings.insert("picker".into(),serde_json::json!({"provider":{"hidden_efforts":hidden_efforts,"order":order}}));
        v.package_visual_settings.insert(format!("package-{p:03}"),settings);
    }
    v.validate().unwrap();
    assert!(serde_json::to_string_pretty(&v).unwrap().len()<4*1024*1024);
    Arc::new(v)
}
fn anon()->usize {
 std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()
}
fn main(){
 let args:Vec<_>=std::env::args().collect();
 let p:usize=args[2].parse().unwrap();let n:usize=args[3].parse().unwrap();
 let state=fixture(p,n);
 if args[1]=="check" {
   for (p,n) in [(0,0),(1,3),(1,100),(12,420)] {
    let mut state=fixture(p,n);
    let o=old(&state);let s=new(&state);
    assert!(Arc::ptr_eq(&s.value,&state));
    assert_eq!(o.path,s.path); assert_eq!(o.agent,s.agent);
    let first=serde_json::to_vec(&o.value).unwrap();
    assert_eq!(first,serde_json::to_vec(s.value.as_ref()).unwrap());
    Arc::make_mut(&mut state).view.scale=125;
    assert_eq!(first,serde_json::to_vec(s.value.as_ref()).unwrap());
    assert_ne!(first,serde_json::to_vec(state.as_ref()).unwrap());
   }
   println!("parity passed");return;
 }
 let bytes=serde_json::to_vec(state.as_ref()).unwrap().len();
 let before=anon();
 let reps:usize=args[4].parse().unwrap();
 let start=Instant::now();
 if args[1]=="old" {
   for _ in 0..reps { black_box(old(black_box(&state))); }
   let total=start.elapsed().as_nanos();
   let live=old(&state);
   let after=anon();
   black_box(live);
   println!("{bytes},{},{before},{after}",total/reps as u128);
 } else {
   for _ in 0..reps { black_box(new(black_box(&state))); }
   let total=start.elapsed().as_nanos();
   let live=new(&state);
   let after=anon();
   black_box(live);
   println!("{bytes},{},{before},{after}",total/reps as u128);
 }
}
