use std::{sync::atomic::{AtomicBool,Ordering},hint::black_box};
struct RenderImage{data:Vec<image::Frame>}
impl RenderImage{pub fn new(data:Vec<image::Frame>)->Self{Self{data}}}
mod new;
fn cpu()->u64 {let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn main(){
 let bytes=std::fs::read("w-thumbnail-cancel/harness/animated-30.webp").unwrap();
 let cancelled=AtomicBool::new(false);
 let reference=new::prepare(bytes.clone(),96).unwrap();
 let demand=new::prepare_demanded(bytes.clone(),96,&||!cancelled.load(Ordering::SeqCst)).unwrap();
 assert_eq!(reference.pixels,demand.pixels);
 assert_eq!(reference.image.data.len(),demand.image.data.len());
 for(a,b)in reference.image.data.iter().zip(&demand.image.data){assert_eq!(a.buffer().as_raw(),b.buffer().as_raw());assert_eq!(a.delay(),b.delay());}
 let run=|active:bool|{
 let t=cpu();let n=6;
 for _ in 0..n {
   let p=if active {new::prepare_demanded(black_box(bytes.clone()),96,&||!cancelled.load(Ordering::SeqCst)).unwrap()}else{new::prepare(black_box(bytes.clone()),96).unwrap()};
   black_box(p);
 }
 (cpu()-t)as f64/n as f64/1e6
 };
 for _ in 0..2{black_box(run(false));black_box(run(true));}
 for i in 0..9{
 let(a,b,c)=if i%2==0{(run(false),run(false),run(true))}else{let c=run(true);(run(false),run(false),c)};
 println!("control A={a:.5} A={b:.5} B={c:.5}");
 }
}
