include!("bench-mods.rs");
use std::{path::PathBuf,fs,time::Instant,hint::black_box,sync::atomic::{AtomicBool,Ordering}};
#[derive(Debug,Clone,Default)]struct SkillRuntimeSettings{disabled:Vec<String>,packages:Vec<SkillPackageRoot>}
#[derive(Debug,Clone)]struct SkillPackageRoot{id:String,root:PathBuf,enabled:bool}
fn ticks()->u64{let s=fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()}
fn main(){
 let args:Vec<_>=std::env::args().collect();let root=PathBuf::from("/tmp/modules-skill-cancel-final/fixtures");
 if args[1]=="setup"{
  for (kind,count,desc,body) in [("small",8,"check source".to_owned(),1024),("ordinary",128,"check source and report evidence".to_owned(),2048),("wide",128,"🦀".repeat(1024),8192),("dirs",257,String::new(),0)] {
   let p=root.join(kind);fs::create_dir_all(&p).unwrap();
   for i in 0..count {
    let name=format!("skill-{i:03}");let d=p.join(&name);fs::create_dir_all(&d).unwrap();
    if !desc.is_empty(){fs::write(d.join("SKILL.md"),format!("---\nname: {name}\ndescription: {desc}\n---\n{}\n","x".repeat(body))).unwrap();}
   }
  }
  return
 }
 let p=root.join(&args[1]);let mode=&args[2];let n:usize=args[3].parse().unwrap();
 let flag=AtomicBool::new(false);
 let old=||old::discover_from_roots(None,&p,old::BodyMode::Omit);
 let new=||new::discover_from_roots_checked(None,&p,new::BodyMode::Omit,&mut || {
  if black_box(&flag).load(Ordering::SeqCst){Err("context provider canceled".to_owned())}else{Ok(())}
 });
 assert_eq!(format!("{:?}",old()),format!("{:?}",new()));
 if mode=="stop"{
  // Model an actual Stop arriving at the 6th existing invocation check.
  for _ in 0..7 {
   let mut probes=0;let t=ticks();let start=Instant::now();
   for _ in 0..n{
    probes=0;
    let r=new::discover_from_roots_checked(None,&p,new::BodyMode::Omit,&mut || {
      probes+=1;if probes>=6{Err("context provider canceled".to_owned())}else{Ok(())}
    });
    assert_eq!(r.unwrap_err(),"context provider canceled");
   }
   println!("{} stop probes={} wall={:.4} cpu={:.4}",args[1],probes,start.elapsed().as_secs_f64()*1000./n as f64,(ticks()-t)as f64*10./n as f64);
  }
  return;
 }
 let go=|r:usize|{if r==2{black_box(new()).unwrap();}else{black_box(old()).unwrap();}};
 for rep in 0..7{for r in [rep%3,(rep+1)%3,(rep+2)%3]{let t=ticks();let start=Instant::now();for _ in 0..n{go(r)};println!("{} {} {:.4} {:.4}",args[1],r,start.elapsed().as_secs_f64()*1000./n as f64,(ticks()-t)as f64*10./n as f64);}}
}
