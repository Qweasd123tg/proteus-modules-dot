use std::{sync::{Arc,Weak,atomic::{AtomicBool,Ordering}},hint::black_box,cell::{Cell,RefCell},io::Cursor};
struct RenderImage { data:Vec<image::Frame> }
impl RenderImage { pub fn new(data:Vec<image::Frame>)->Self{Self{data}} }
mod old;
mod new;
fn cpu()->u64 {let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn gif_fixture(w:u16,h:u16,count:usize)->Vec<u8>{
 use std::borrow::Cow;
 let mut bytes=Vec::new();{
 let mut encoder=gif::Encoder::new(&mut bytes,w,h,&[]).unwrap();
 for i in 0..count{
  let mut pixels=vec![0;w as usize*h as usize];
  for (x,pixel) in pixels.iter_mut().enumerate(){*pixel=((x/113+i)%4) as u8;}
  let frame=gif::Frame{width:w,height:h,delay:3+i as u16,dispose:gif::DisposalMethod::Keep,palette:Some(vec![1,2,3,100,50,60,99,12,10,30,210,200]),buffer:Cow::Owned(pixels),..Default::default()};
  encoder.write_frame(&frame).unwrap();
 }
 }bytes
}
fn png_fixture(w:u32,h:u32)->Vec<u8>{
 let im=image::RgbaImage::from_fn(w,h,|x,y|image::Rgba([(x%251) as u8,(y%251) as u8,87,255]));
 let mut bytes=Cursor::new(Vec::new());image::DynamicImage::ImageRgba8(im).write_to(&mut bytes,image::ImageFormat::Png).unwrap();bytes.into_inner()
}
fn equal(a:&old::Preview,b:&new::Preview){
 assert_eq!(a.pixels,b.pixels);
 assert_eq!(a.image.data.len(),b.image.data.len());
 for (old,new) in a.image.data.iter().zip(&b.image.data) {
  assert_eq!(old.buffer().dimensions(),new.buffer().dimensions());
  assert_eq!(old.buffer().as_raw(),new.buffer().as_raw());
  assert_eq!(old.delay(),new.delay());
 }
}
fn run(bytes:&[u8],edge:u32,stop:usize,mode:&str)->(usize,bool,Option<new::Preview>){
 let owner=RefCell::new(Some(Arc::new(())));
 let weak=Arc::downgrade(owner.borrow().as_ref().unwrap());
 let checks=Cell::new(0);
 let cancelled=AtomicBool::new(false);
 let next=new::prepare_demanded(bytes.to_vec(),edge,&||{
   let n=checks.get()+1;checks.set(n);
   if mode!="live" && n==stop {owner.borrow_mut().take(); cancelled.store(mode!="waiter",Ordering::SeqCst);}
   // actual worker predicate; test simulates UI retirement proof at exact check
   !cancelled.load(Ordering::SeqCst)
 });
 match next{
   Ok(preview)=>(checks.get(),true,Some(preview)),
   Err(e)=>{
     assert_eq!(e.to_string(),"image viewer was closed");
     (checks.get(),false,None)
   }
 }
}
fn bench(name:&str,bytes:Vec<u8>,stop:usize,reps:usize){
 let edge=96;
 let a=old::prepare(bytes.clone(),edge).unwrap();
 let b=run(&bytes,edge,stop,"live");
 equal(&a,b.2.as_ref().unwrap());
 let cancelled=run(&bytes,edge,stop,"closed");
 let waiter=run(&bytes,edge,stop,"waiter");
 equal(&a,waiter.2.as_ref().unwrap());
 assert_eq!(b.0,waiter.0);
 if stop!=0 {
   assert!(!cancelled.1);assert_eq!(cancelled.0,stop);
 }else{assert!(cancelled.1);assert_eq!(b.0,0);}
 println!("PARITY {name} bytes={} frames={} live_checks={} cancel_checks={} cancel_success={} waiter_checks={}",bytes.len(),a.image.data.len(),b.0,cancelled.0,cancelled.1,waiter.0);
 // Ordinary controls perform production-equivalent weak and atomic reads, no test
 // instrumentation in the live candidate. No-copy comparison: both receive owned Vec.
 let cancelled=AtomicBool::new(false);
 let timed=|mode:&str|{
   let t=cpu();
   for _ in 0..reps{
    match mode{
      "old"=>{black_box(old::prepare(black_box(bytes.clone()),edge).unwrap());},
      "live"=>{black_box(new::prepare_demanded(black_box(bytes.clone()),edge,&||!cancelled.load(Ordering::SeqCst)).unwrap());},
      _=>{black_box(run(&bytes,edge,stop,mode));},
    }
   }
   (cpu()-t) as f64/reps as f64/1e6
 };
 for i in 0..7{
  let(a,b,c)=if i%2==0{(timed("old"),timed("old"),timed("live"))}else{let c=timed("live");(timed("old"),timed("old"),c)};
  let cancelled=timed("closed");
  println!("{name} A={a:.5} A={b:.5} B={c:.5} cancelled={cancelled:.5}");
 }
}
fn main(){
 bench("static-small",png_fixture(64,64),0,100);
 bench("static-huge",png_fixture(2048,1536),0,3);
 bench("GIF-generic-24",gif_fixture(512,512,24),3,2);
 bench("GIF-stream-8",gif_fixture(2501,2000,8),11,1);
 bench("WebP-30",std::fs::read("w-thumbnail-cancel/harness/animated-30.webp").unwrap(),3,2);
}
