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
mod persistence;
use std::sync::mpsc;
use std::hash::{Hash,Hasher};
use std::collections::hash_map::DefaultHasher;
use std::time::Duration;

trait Record: Send+Sync+'static {
    fn make(state:&Arc<VisualConfig>)->Arc<Self>;
    fn value(&self)->&VisualConfig;
}
impl Record for VisualWrite {
    fn make(state:&Arc<VisualConfig>)->Arc<Self>{old(state)}
    fn value(&self)->&VisualConfig {&self.value}
}
impl Record for NewVisualWrite {
    fn make(state:&Arc<VisualConfig>)->Arc<Self>{new(state)}
    fn value(&self)->&VisualConfig {&self.value}
}
// Exact JSON validation and serializer route, no disk I/O.
fn serialize(v:&VisualConfig)->(usize,u64) {
    v.validate().unwrap();
    let text=serde_json::to_string_pretty(v).unwrap()+"\n";
    assert!(text.len() <= 4*1024*1024);
    let mut hash=DefaultHasher::new();
    text.hash(&mut hash);
    (text.len(),hash.finish())
}
fn edit<T:Record>(state:&mut Arc<VisualConfig>,scale:u16,writer:&persistence::Writer<T>)->u64{
    // Exact value mutation and publication ownership from visual::edit; no UI side effects.
    let previous=state.as_ref();
    let mut value=previous.clone();
    value.view.scale=scale;
    let changed=value != *previous;
    if changed {value.validate().unwrap();}
    assert!(changed);
    *state=Arc::new(value);
    writer.submit(T::make(state)).unwrap()
}
fn hwm()->usize {
 std::fs::read_to_string("/proc/self/status").unwrap().lines().find(|x|x.starts_with("VmHWM:")).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()
}
fn ticks()->u64 {
 let text=std::fs::read_to_string("/proc/self/stat").unwrap();
 let fields:Vec<_>=text.rsplit_once(") ").unwrap().1.split_whitespace().collect();
 fields[11].parse::<u64>().unwrap()+fields[12].parse::<u64>().unwrap()
}
fn run<T:Record>(packages:usize,rows:usize,turns:usize,stall:bool,sample:bool) {
 let mut state=fixture(packages,rows);
 let scales=[125,150,175,200,75,80,90,100];
 // Compute exact independently serialized references before timing. Temporary value dropped.
 let expect:Vec<_>=scales.iter().map(|scale| {
     let mut v=state.as_ref().clone();v.view.scale=*scale;serialize(&v)
 }).collect();
 let before=anon();
 let (started_send,started_recv)=mpsc::channel();
 let (release_send,release_recv)=mpsc::channel();
 let (saved_send,saved_recv)=mpsc::channel();
 let mut first=true;
 let (writer,notify)=persistence::Writer::<T>::new(move|work|{
    if first {
       first=false;
       started_send.send(()).unwrap();
       if stall {release_recv.recv().unwrap();}
    }
    let result=serialize(work.value());
    saved_send.send((work.value().view.scale,result)).unwrap();
    Ok(())
 }).unwrap();
 let mut peak=before;
 let mut update_peak=||{if sample {peak=peak.max(anon());}};
 let cpu=ticks();
 let start=Instant::now();
 let submit_start=Instant::now();
 assert_eq!(edit(&mut state,scales[0],&writer),1);
 started_recv.recv().unwrap();
 if !stall {
      assert_eq!(saved_recv.recv().unwrap(),(scales[0],expect[0]));
      notify.recv_blocking().unwrap();
 }
 update_peak();
 for i in 1..turns {
    assert_eq!(edit(&mut state,scales[i%8],&writer),i as u64+1);
    update_peak();
    if !stall {
       assert_eq!(saved_recv.recv().unwrap(),(scales[i%8],expect[i%8]));
       notify.recv_blocking().unwrap();
    }
 }
 let submitted=submit_start.elapsed().as_nanos();
 let retained=anon();
 if stall {
    release_send.send(()).unwrap();
    assert_eq!(saved_recv.recv().unwrap(),(scales[0],expect[0]));
    assert_eq!(saved_recv.recv().unwrap(),(scales[(turns-1)%8],expect[(turns-1)%8]));
 }
 assert!(writer.shutdown().wait(Duration::from_secs(10)));
 let elapsed=start.elapsed().as_nanos();
 let completion=writer.completion().unwrap();
 assert_eq!(completion.revision,turns as u64);
 assert_eq!(completion.problem_for(turns as u64),Some(None));
 let end=anon();
 black_box(state);
 println!("{submitted},{elapsed},{before},{retained},{peak},{end},{},{}",hwm(),ticks()-cpu);
}
fn main() {
 let a:Vec<_>=std::env::args().collect();
 let p=a[2].parse().unwrap();let n=a[3].parse().unwrap();let t=a[4].parse().unwrap();let stall=a[5]=="stall";let sample=a[6]=="sample";
 if a[1]=="old" {run::<VisualWrite>(p,n,t,stall,sample)}else{run::<NewVisualWrite>(p,n,t,stall,sample)}
}
