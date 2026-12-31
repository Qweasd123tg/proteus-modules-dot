include!("bench-mods.rs");
use std::{path::{Path,PathBuf},fs,time::Instant,hint::black_box};
#[derive(Debug,Clone,Default)]struct SkillRuntimeSettings{disabled:Vec<String>,packages:Vec<SkillPackageRoot>}
#[derive(Debug,Clone)]struct SkillPackageRoot{id:String,root:PathBuf,enabled:bool}
fn main(){
 let args:Vec<_>=std::env::args().collect();let root=PathBuf::from("/tmp/modules-skill-overcap/fixtures");
 let local=PathBuf::from("/tmp/modules-skill-identity-overflow/fixtures");
 if args[1]=="setup" {
    let p=local.join("many");fs::create_dir_all(&p).unwrap();
    for i in 0..16384 {
      let name=format!("skill-{i:05}-{}", "x".repeat(40));
      let dir=p.join(&name);fs::create_dir_all(&dir).unwrap();
      fs::write(dir.join("SKILL.md"),format!("---\nname: {name}\ndescription: Check source\n---\nBody\n")).unwrap();
    }
    return;
 }
 let user=if args[1]=="many" {local.join("many")}else{root.join(&args[1])};
 let project=if args[1]=="over" {root.join("project")}else{root.join("missing")};
 let old=||old::discover_from_roots(Some(&user),&project,old::BodyMode::Selected("skill-00000"));
 let new=||new::discover_from_roots(Some(&user),&project,new::BodyMode::Selected("skill-00000"));
 let mode=&args[2];let n:usize=args[3].parse().unwrap();
 if mode=="parity"{assert_eq!(format!("{:?}",old()),format!("{:?}",new()));println!("{} parity ok",args[1]);return}
 let go=|r:usize|{if r==2 {black_box(new()).ok();}else{black_box(old()).ok();}};
 if mode=="memory" {
   go(n);
   let m=fs::read_to_string("/proc/self/status").unwrap();let p=fs::read_to_string("/proc/self/smaps_rollup").unwrap();
   println!("{} {} {} {}",args[1],n,m.lines().find(|x|x.starts_with("VmHWM:")).unwrap(),p.lines().find(|x|x.starts_with("Pss_Anon:")).unwrap());return;
 }
 let ticks=||{let s=fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()};
 for pair in 0..7{for route in [pair%3,(pair+1)%3,(pair+2)%3]{let t=ticks();let start=Instant::now();for _ in 0..n{go(route);}println!("{} {} {:.3} {:.3}",args[1],route,start.elapsed().as_secs_f64()*1000./n as f64,(ticks()-t)as f64*10./n as f64);}}
}
