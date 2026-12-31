use std::{sync::Arc, hint::black_box,time::Instant, io::Cursor};
#[derive(Clone,Copy,PartialEq,Eq,Debug)]struct Dim(i32);
#[derive(Clone,Copy,PartialEq,Eq,Debug)]struct Size {width:Dim,height:Dim}
struct RenderImage { data: Vec<image::Frame> }
impl RenderImage {
 pub fn new(data: Vec<image::Frame>) -> Self { Self { data } }
 pub fn as_bytes(&self,i:usize)->Option<&[u8]>{self.data.get(i).map(|f|f.buffer().as_raw().as_slice())}
 pub fn size(&self,i:usize)->Size{let (w,h)=self.data[i].buffer().dimensions();Size{width:Dim(w as i32),height:Dim(h as i32)}}
 pub fn delay(&self,i:usize)->image::Delay{self.data[i].delay()}
 pub fn frame_count(&self)->usize{self.data.len()}
}
mod old;mod new;
fn fixture(w:u32,h:u32,mode:&str,path:&str){
 let mut seed=0x123456789abcdefu64;
 let mut rnd=||{seed ^=seed<<13;seed ^=seed>>7;seed ^=seed<<17;seed as u8};
 let image=match mode{
   "png-random" => image::DynamicImage::ImageRgba8(image::RgbaImage::from_fn(w,h,|_,_|image::Rgba([rnd(),rnd(),rnd(),rnd()]))),
   "png16"=>image::DynamicImage::ImageLuma16(image::ImageBuffer::from_fn(w,h,|x,y|image::Luma([(x*19+y*17) as u16]))),
   _=>image::DynamicImage::ImageRgb8(image::RgbImage::from_fn(w,h,|x,y|image::Rgb([(x/8+y/7)as u8,(2*x+3*y)as u8,(x+y/9)as u8])))
 };
 let format=if mode.starts_with("png"){image::ImageFormat::Png}else if mode=="jpg"{image::ImageFormat::Jpeg}else if mode=="webp"{image::ImageFormat::WebP}else{image::ImageFormat::Gif};
 let mut bytes=Cursor::new(Vec::new());image.write_to(&mut bytes,format).unwrap();println!("fixture {mode} {w}x{h} bytes {}",bytes.get_ref().len());std::fs::write(path,bytes.get_ref()).unwrap();
}
fn clock()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn status(key:&str)->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find(|s|s.starts_with(key)).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()}
fn equal(a:&old::Preview,b:&new::Preview){assert_eq!(a.image.frame_count(),b.image.frame_count());assert_eq!(a.pixels,b.pixels);
 for i in 0..a.image.frame_count(){assert_eq!(a.image.as_bytes(i),b.image.as_bytes(i));assert_eq!(a.image.size(i),b.image.size(i));assert_eq!(a.image.delay(i),b.image.delay(i));}}
fn main(){
 let a:Vec<_>=std::env::args().collect();
 if a[1]=="generate"{fixture(a[3].parse().unwrap(),a[4].parse().unwrap(),&a[2],&a[5]);return;}
 let path=&a[2];let bytes=Arc::new(std::fs::read(path).unwrap());let owner=Arc::new(());let weak=Arc::downgrade(&owner);
 if a[1]=="verify"{let x=old::large_while_owned((*bytes).clone(),&weak);let y=new::large_shared_while_owned(bytes.clone(),&weak);match (x,y){(Ok(x),Ok(y))=>equal(&x,&y),(Err(e),Err(f))=>assert_eq!(e.to_string(),f.to_string()),_=>panic!("mismatched result")};println!("parity {path}, bytes {}",bytes.len());return;}
 if a[1]=="memory"{
   let before=status("VmRSS:");let c=clock();let wall=Instant::now();
   let out=if a[3]=="new"{new::large_shared_while_owned(bytes.clone(),&weak).unwrap().pixels}else{old::large_while_owned((*bytes).clone(),&weak).unwrap().pixels};
   let cpu=(clock()-c)as f64/1e6;
   println!("memory {path} {} size={} cpu={cpu:.3} wall={:.3} before={before} hwm={} pixels={out}",a[3],bytes.len(),wall.elapsed().as_secs_f64()*1000.,status("VmHWM:"));
   return;
 }
 let reps=a[3].parse::<usize>().unwrap();let mode=&a[4];
 let run=|candidate:bool|{let c=clock();for _ in 0..reps{
   if mode=="shared"{if candidate{black_box(new::large_shared_while_owned(black_box(bytes.clone()),&weak).unwrap());}else{black_box(old::large_while_owned(black_box((*bytes).clone()),&weak).unwrap());}}
   else if mode=="owned"{if candidate{black_box(new::large_while_owned(black_box((*bytes).clone()),&weak).unwrap());}else{black_box(old::large_while_owned(black_box((*bytes).clone()),&weak).unwrap());}}
   else{if candidate{black_box(new::prepare(black_box(bytes.as_slice()),384).unwrap());}else{black_box(old::prepare(black_box(bytes.as_slice()),384).unwrap());}}
 }(clock()-c) as f64 / reps as f64 /1e6};
 let _=run(false);let _=run(true);for i in 0..7{let(a,b,c)=if i%2==0{(run(false),run(false),run(true))}else{let c=run(true);(run(false),run(false),c)};println!("{path} {mode} {a:.3} {b:.3} {c:.3}");}
}
