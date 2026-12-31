fn item(len:usize) -> SessionInboxInfo {
    let mut v:SessionInboxInfo=serde_json::from_value(serde_json::json!({"id":"pending-id","sessionID":"ses","type":"user","delivery":"queue","time":{"created":1},"payload":{"text":""}})).unwrap();
    if let SessionInboxInfo::User(u)=&mut v {u.payload.text="x".repeat(len)}
    v
}
fn changed_item(v:&mut SessionInboxInfo,mode:&str){
    let SessionInboxInfo::User(u)=v else{unreachable!()};
    match mode {
      "same"=>{},
      "last"=>{u.payload.text.pop();u.payload.text.push('z');},
      "first"=>{u.payload.text.replace_range(0..1,"z");},
      "short"=>{u.payload.text.truncate(u.payload.text.len()/2);},
      "time"=>{u.time.created=2.},
      "metadata"=>{u.payload.metadata=Some(Default::default())},
      "files"=>{u.payload.files=Some(Default::default())},
      "agents"=>{u.payload.agents=Some(Default::default())},
      "skills"=>{u.payload.skills=Some(Default::default())},
      _=>unreachable!()
    }
}
fn resident(v:&SessionInboxInfo)->Transcript{
    let current=row(v).unwrap();
    Transcript{items:vec![current],keys:vec![MessageKey(1)],streaming:HashSet::from([(MessageKey(1),0)]),parts:Some(Box::new(PartIndex{message:MessageKey(1)}))}
}
fn initial(v:&SessionInboxInfo)->State{State{sessions:Sessions{record:Record{transcript:Some(resident(v)),pending:vec![v.clone()]}},changes:0,eligible:true}}
#[test]fn admit_equivalence(){
 for len in [1,128,65535,65536,65537,1048576]{
  for mode in ["same","first","last","short","time","files","agents","skills","metadata"]{
    let v=item(len);let mut incoming=v.clone();changed_item(&mut incoming,mode);let mut a=initial(&v);let mut b=initial(&v);
    a.admit_old(incoming.clone());b.admit_new(incoming);
    let aa=a.sessions[0].transcript.as_ref().unwrap();let bb=b.sessions[0].transcript.as_ref().unwrap();
    assert_eq!(serde_json::to_vec(&aa.items).unwrap(),serde_json::to_vec(&bb.items).unwrap());
    assert_eq!(a.sessions[0].pending,b.sessions[0].pending);assert_eq!(a.changes,b.changes);assert_eq!(aa.keys,bb.keys);assert_eq!(aa.streaming,bb.streaming);assert!(aa.parts.is_none()&&bb.parts.is_none());
  }
 }
}
trait TestUser{fn as_user(&self)->Option<&SessionMessageUser>;}
impl TestUser for SessionMessageInfo{fn as_user(&self)->Option<&SessionMessageUser>{if let Self::User(u)=self{Some(u)}else{None}}}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let len:usize=a[2].parse().unwrap();let loops:usize=a[3].parse().unwrap();let mode=&a[4];let v=item(len);let mut incoming=v.clone();changed_item(&mut incoming,mode);let mut state=initial(&v);
 let before=memory();let t=std::time::Instant::now();for i in 0..loops {
    // Alternating changed inputs keeps the real changed path hot.
    let item=if i%2==0{&incoming}else{&v};if old{black_box(&mut state).admit_old(black_box(item).clone())}else{black_box(&mut state).admit_new(black_box(item).clone())}
 }
 let elapsed=t.elapsed().as_nanos();black_box(&state);let after=memory();println!("{elapsed} {} {} {} {}",before.0,before.1,after.0,after.1);
}
