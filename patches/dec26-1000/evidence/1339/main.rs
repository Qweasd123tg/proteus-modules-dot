use std::{sync::Arc, hint::black_box, time::Instant};
struct RenderImage { data: Vec<image::Frame> }
impl RenderImage {
    pub fn new(data: Vec<image::Frame>) -> Self { Self { data } }
    pub fn as_bytes(&self, i: usize) -> Option<&[u8]> { self.data.get(i).map(|frame| frame.buffer().as_raw().as_slice()) }
    pub fn size(&self,i:usize)->(u32,u32){ self.data[i].buffer().dimensions() }
    pub fn delay(&self,i:usize)->image::Delay { self.data[i].delay() }
    pub fn frame_count(&self)->usize {self.data.len()}
}
mod old;
mod new;
fn fixture(w:u16,h:u16,count:usize)->Vec<u8>{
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
fn main(){
 let args:Vec<_>=std::env::args().collect();let n:usize=args.get(1).unwrap().parse().unwrap();let w:u16=args.get(2).unwrap().parse().unwrap();let h:u16=args.get(3).unwrap().parse().unwrap();
 let bytes=fixture(w,h,n);
 let owner=Arc::new(());let weak=Arc::downgrade(&owner);
 let reference=old::large(bytes.clone()).unwrap();let actual=new::large_while_owned(bytes.clone(),&weak).unwrap();
 assert_eq!(actual.pixels,reference.pixels);
 assert_eq!(actual.image.frame_count(),reference.image.frame_count());
 for i in 0..actual.image.frame_count(){assert_eq!(actual.image.as_bytes(i),reference.image.as_bytes(i));assert_eq!(actual.image.delay(i),reference.image.delay(i));assert_eq!(actual.image.size(i),reference.image.size(i));}
 let stat=||std::fs::read_to_string("/proc/self/schedstat").unwrap().split_whitespace().next().unwrap().parse::<u64>().unwrap();
 for mode in ["old","new","cancel","old","new","cancel","old","old"] {
  let reps=if w>2048{2}else{8};
  let t0=stat();let wall=Instant::now();
  for _ in 0..reps{
   if mode=="old"{black_box(old::large(black_box(bytes.clone())).unwrap());}
   else if mode=="new"{black_box(new::large_while_owned(black_box(bytes.clone()),&weak).unwrap());}
   else {
      let stop_at=if w>2048 {n+6}else{5};
      let error=new::cancelled_at(black_box(bytes.clone()),stop_at).err().expect("cancel");
      assert_eq!(error.to_string(),"image viewer was closed");
   }
  }
  println!("{w} {h} {n} {mode} {:.3} {:.3}",(stat()-t0) as f64/reps as f64/1e6,wall.elapsed().as_secs_f64()*1000./reps as f64);
 }
}
