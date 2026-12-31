use std::{fs::{self,File,OpenOptions},io::{self,Write,BufWriter,Seek,SeekFrom},sync::atomic::{AtomicBool,Ordering},hint::black_box,time::Instant};
#[derive(Debug)]struct ProcessModuleError;
include!("bench-snippet.rs");
fn ticks()->u64{let s=fs::read_to_string("/proc/self/stat").unwrap();let f=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();f[11].parse::<u64>().unwrap()+f[12].parse::<u64>().unwrap()}
#[inline(never)]
fn run<W:Write>(mut target:W, (mode,direct,source,replacement):(&str,&[u8],&str,&str)){
    match mode{
      "tiny"|"direct"=>target.write_all(black_box(direct)),
      "grow-stream"=>write_replacements(&mut target,source,source.match_indices("a"),replacement),
      "grow-page"=>write_growing_runs(&mut target,source,0..source.len(),replacement),
      _=>panic!(),
    }.unwrap();
}
fn main(){
 let args:Vec<_>=std::env::args().collect();
 let mode=&args[1];let n:usize=args[2].parse().unwrap();
 let mut file=OpenOptions::new().create(true).truncate(true).write(true).open("/tmp/modules-edit-cancel-final/bench-file").unwrap();
 let stop=AtomicBool::new(false);
 let direct=vec![b'x';if mode=="tiny"{64}else{2*1024*1024}];
 let source="a".repeat(if mode=="grow-page"{256*1024}else{1024});
 let replacement="b".repeat(if mode=="grow-page"{4}else{4096});
 let run_data = (&mode[..], &direct[..], &source[..], &replacement[..]);
 // Pre-touch the final file to keep first growth allocation out of both controls.
 run(&mut file, run_data);
 for rep in 0..7 {for route in [rep%3,(rep+1)%3,(rep+2)%3] {
   let start=Instant::now();let t=ticks();
   for _ in 0..n{
      file.seek(SeekFrom::Start(0)).unwrap();
      if route==2 {
         let mut checked=CheckedEditWriter::new(&mut file,||Ok(black_box(&stop).load(Ordering::Relaxed)));
         run(&mut checked,run_data);checked.check_stop().unwrap();
      } else { run(&mut file,run_data); }
   }
   println!("{mode} {route} {:.4} {:.4}",start.elapsed().as_secs_f64()*1000./n as f64,(ticks()-t)as f64*10./n as f64);
 }}
 fs::remove_file("/tmp/modules-edit-cancel-final/bench-file").unwrap();
}
