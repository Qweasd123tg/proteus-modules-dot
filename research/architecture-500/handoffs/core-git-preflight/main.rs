mod pinned;
use std::{process::{Command,Stdio},path::Path, time::Instant};
fn main(){
 let args:Vec<_>=std::env::args().collect();
 let cwd=Path::new(&args[1]);let n:usize=args[2].parse().unwrap();
 for rep in 0..7 {
  let mut protect=0.;let mut final_status=0.;
  for _ in 0..n {
   let mut c=Command::new("git");c.current_dir(cwd).env("GIT_CONFIG_NOSYSTEM","1").env("GIT_CONFIG_GLOBAL","/dev/null");
   let start=Instant::now();
   pinned::protect_readonly_git(&mut c).unwrap();
   protect+=start.elapsed().as_secs_f64()*1000.;
   c.args(["status","--short","--branch"]).stdout(Stdio::null()).stderr(Stdio::null());
   let t=Instant::now();assert!(c.status().unwrap().success());
   final_status+=t.elapsed().as_secs_f64()*1000.;
  }
  println!("{rep} {:.3} {:.3}",protect/n as f64,final_status/n as f64);
 }
}
