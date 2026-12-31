use std::{fs::{self,File},io::{self,Read},path::{Path,PathBuf},hint::black_box,time::Instant};
const MAX_EDIT_FILE_BYTES:u64=2*1024*1024;
include!("snippet.rs");
fn ticks()->u64{let s=fs::read_to_string("/proc/self/stat").unwrap();let f=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();f[11].parse::<u64>().unwrap()+f[12].parse::<u64>().unwrap()}
fn main(){
 let args:Vec<_>=std::env::args().collect();let path=PathBuf::from("/tmp/modules-edit-bounded-final/bench-input");
 let size:usize=args[2].parse().unwrap();
 if args[1]=="growth" {
   let f=File::create(&path).unwrap();f.set_len(MAX_EDIT_FILE_BYTES-1).unwrap();let initial=fs::metadata(&path).unwrap().len();assert!(initial<MAX_EDIT_FILE_BYTES);f.set_len(size as u64).unwrap();drop(f);
   let start=Instant::now();let result=if args[3]=="old"{fs::read_to_string(&path)}else{read_edit_content(&path)};
   let status=fs::read_to_string("/proc/self/status").unwrap();let smaps=fs::read_to_string("/proc/self/smaps_rollup").unwrap();
   println!("{} {:.3} {:?} {} {}",args[3],start.elapsed().as_secs_f64()*1000.,result.as_ref().map(String::len).map_err(|e|e.to_string()),status.lines().find(|l|l.starts_with("VmHWM:")).unwrap(),smaps.lines().find(|l|l.starts_with("Pss_Anon:")).unwrap());
   black_box(result).ok();fs::remove_file(&path).unwrap();return
 }
 let bytes=match args[1].as_str(){"ascii"=>vec![b'x';size],"unicode"=>"я🙂".repeat(size/6).into_bytes(),"invalid"=>{let mut v=vec![b'x';size];v[size-1]=0xff;v},_=>panic!()};
 fs::write(&path,&bytes).unwrap();
 assert_eq!(fs::read_to_string(&path).map_err(|e|e.to_string()),read_edit_content(&path).map_err(|e|e.to_string()));
 let n:usize=args[3].parse().unwrap();
 let go=|r:usize|{if r==2 {black_box(read_edit_content(&path)).ok();}else{black_box(fs::read_to_string(&path)).ok();}};
 for rep in 0..9{for route in [rep%3,(rep+1)%3,(rep+2)%3]{let before=ticks();let start=Instant::now();for _ in 0..n{go(route);}println!("{} {} {route} {:.4} {:.4}",args[1],size,start.elapsed().as_secs_f64()*1000./n as f64,(ticks()-before) as f64*10./n as f64);}}
 fs::remove_file(&path).unwrap();
}
