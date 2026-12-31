#[inline(never)] fn before(p:&Pending<PermissionRequest>,q:&Pending<FormInfo>,root:&str,family:&[SessionID])->u8 {
 let members=||std::iter::once(root).chain(family.iter().map(SessionID::as_str).filter(|id|*id!=root));
 if members().any(|id| !p.of(id).map(|item|&item.info).collect::<Vec<_>>().is_empty()){1}
 else if members().any(|id| !q.of(id).filter(|_|id!=GLOBAL).collect::<Vec<_>>().is_empty()){2}else{0}
}
#[inline(never)] fn after(p:&Pending<PermissionRequest>,q:&Pending<FormInfo>,root:&str,family:&[SessionID])->u8{
 if p.any_member(root,family,false){1}else if q.any_member(root,family,true){2}else{0}
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let choice=&args[1];let n:usize=args[2].parse().unwrap();let m:usize=args[3].parse().unwrap();let scenario=&args[4];let loops:usize=args[5].parse().unwrap();
 let family:Vec<_>=(0..n).map(|i|SessionID(format!("ses_{i:08}"))).collect();let root="ses_root";
 let owners=(0..m).map(|i| if scenario=="root"&&i==0 {root.to_owned()} else if scenario=="late"&&i+1==m&&n!=0{family[n-1].0.clone()} else if scenario=="global"{GLOBAL.to_owned()}else{format!("foreign_{i:08}")}).collect::<Vec<_>>();
 let p=Pending{list: if scenario=="forms"||scenario=="global"{vec![]}else{owners.iter().enumerate().map(|(i,owner)|Waiting{info:PermissionRequest{id:PermissionID(format!("p{i}")),session_id:SessionID(owner.clone()),..Default::default()},location:Location::new("/project")}).collect()}};
 let q=Pending{list: if scenario=="forms"||scenario=="global"{owners.iter().enumerate().map(|(i,owner)|Waiting{info:FormInfo{id:FormID(format!("f{i}")),session_id:owner.clone(),..Default::default()},location:Location::new("/project")}).collect()}else{vec![]}};
 assert_eq!(before(&p,&q,root,&family),after(&p,&q,root,&family));
 let f=if choice=="old"{before}else{after};let start=std::time::Instant::now();
 for _ in 0..loops{std::hint::black_box(f(std::hint::black_box(&p),std::hint::black_box(&q),std::hint::black_box(root),std::hint::black_box(&family)));}
 println!("{}",start.elapsed().as_nanos());
}
