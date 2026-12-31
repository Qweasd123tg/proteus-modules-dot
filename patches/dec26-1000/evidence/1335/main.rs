include!("bench-mods.rs");
use std::{path::{Path,PathBuf},fs,time::Instant,hint::black_box};
#[derive(Debug,Clone,Default)]struct SkillRuntimeSettings{disabled:Vec<String>,packages:Vec<SkillPackageRoot>}
#[derive(Debug,Clone)]struct SkillPackageRoot{id:String,root:PathBuf,enabled:bool}
fn setup(root:&Path,count:usize,healthy:usize){
 let skills=root.join("skills");fs::create_dir_all(&skills).unwrap();
 for i in 0..count{
   let name=format!("invalid-{i:05}-{}", "very-long-invalid-skill-path-".repeat(6));
   let p=skills.join(name);fs::create_dir_all(&p).unwrap();fs::write(p.join("SKILL.md"),"not frontmatter").unwrap();
 }
 for i in 0..healthy {
   let name=format!("valid-{i:05}");let p=skills.join(&name);fs::create_dir_all(&p).unwrap();
   fs::write(p.join("SKILL.md"),format!("---\nname: {name}\ndescription: Run check\n---\nInstructions\n")).unwrap();
 }
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let root=PathBuf::from("/tmp/modules-skill-warnings/fixtures");
 let cwd=root.join("workspace");
 if args[1]=="setup" {
  fs::create_dir_all(cwd.join(".git")).unwrap();
  setup(&root.join("small"),0,8);
  setup(&root.join("healthy"),0,64);
  setup(&root.join("invalid"),8192,1);
  setup(&root.join("mixed"),128,64);
  return;
 }
 let settings=SkillRuntimeSettings{disabled:vec!["kit:valid-00001".into()],packages:vec![SkillPackageRoot{id:"kit".into(),root:root.join(&args[1]),enabled:true}]};
 let variant=&args[2];let n:usize=args[3].parse().unwrap();
 if variant=="parity"{
   let (a,w)=old::discover_skills(&cwd,&settings,old::BodyMode::Selected("kit:valid-00000")).unwrap();
   let mut warnings=Vec::new();let b=new::discover_skills(&cwd,&settings,new::BodyMode::Selected("kit:valid-00000"),Some(&mut warnings)).unwrap();
   let c=new::discover_skills(&cwd,&settings,new::BodyMode::Selected("kit:valid-00000"),None).unwrap();
   assert_eq!(format!("{a:?}"),format!("{b:?}"));assert_eq!(format!("{a:?}"),format!("{c:?}"));assert_eq!(w,warnings);
   println!("{} parity ok skills={} warnings={} warning_bytes={}",args[1],a.len(),w.len(),w.iter().map(String::len).sum::<usize>());
   return
 }
 let go=||match variant.as_str(){
 "old"=>{let (s,w)=old::discover_skills(&cwd,&settings,old::BodyMode::Omit).unwrap();black_box(s);drop(w);}
 "new"=>{let s=new::discover_skills(&cwd,&settings,new::BodyMode::Omit,None).unwrap();black_box(s);}
 "catalog"=>{let mut w=Vec::new();let s=new::discover_skills(&cwd,&settings,new::BodyMode::Omit,Some(&mut w)).unwrap();black_box(s);drop(w);}
 _=>panic!()
 };
 if args.get(4).is_some_and(|x|x=="memory"){
   go();let m=fs::read_to_string("/proc/self/status").unwrap();let p=fs::read_to_string("/proc/self/smaps_rollup").unwrap();
   println!("{} {} {} {}",args[1],variant,m.lines().find(|x|x.starts_with("VmHWM:")).unwrap(),p.lines().find(|x|x.starts_with("Pss_Anon:")).unwrap());
   return;
 }
 let ticks=||{let s=fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()};
 go(); let before=ticks(); let start=Instant::now();for _ in 0..n{go();}let used=ticks()-before;
 println!("{} {} {:.3} {:.3}",args[1],variant,start.elapsed().as_nanos() as f64/n as f64/1000000.0,used as f64*10.0/n as f64);
}
