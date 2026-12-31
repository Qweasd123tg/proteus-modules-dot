use gpui::*;
use std::{sync::{Arc,Weak},collections::{HashMap,hash_map::RandomState},hash::{BuildHasher,Hash},io::Write, time::Instant};

struct ParsedAsset { source:Arc<str>, svg:ParsedSvg }
struct Memo { map:HashMap<u64,Weak<ParsedAsset>>, hash:RandomState }
impl Default for Memo{fn default()->Self{Self{map:HashMap::new(),hash:RandomState::new()}}}
impl Memo {
 fn load(&mut self, source:Arc<str>, renderer:&SvgRenderer, cached_hash:Option<u64>)->Result<Arc<ParsedAsset>,String>{
   let key=cached_hash.unwrap_or_else(|| self.hash.hash_one(source.as_ref()));
   if let Some(existing)=self.map.get(&key).and_then(Weak::upgrade).filter(|x|x.source.as_ref()==source.as_ref()){return Ok(existing)}
   let svg=renderer.parse_svg(source.as_bytes()).map_err(|e| e.to_string())?;
   let asset=Arc::new(ParsedAsset{source,svg});
   if self.map.len()>=128{self.map.retain(|_,entry|entry.strong_count()!=0);}
   if self.map.len()<128||self.map.contains_key(&key){self.map.insert(key,Arc::downgrade(&asset));}
   Ok(asset)
 }
}
fn tree(n:usize,unique:usize)->Arc<str>{
 let mut svg=String::from(r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2000 2000">"#);
 svg+=&format!("<title>document {unique}</title>");
 for i in 0..n {
   let x=(i*37)%1800; let y=(i*57)%1800;
   std::fmt::Write::write_fmt(&mut svg,format_args!(r##"<path d="M{x} {y} q 12 -8 24 0 l 0 9 q -12 10 -24 0z" fill="#ff8432" stroke="blue"/>"##)).unwrap();
   if i%16==0{std::fmt::Write::write_fmt(&mut svg,format_args!(r#"<text x="{x}" y="{y}" font-family="DejaVu Sans" font-size="12">Node {i}</text>"#)).unwrap();}
 }
 svg+="</svg>";assert!(svg.len()<=1024*1024);svg.into()
}
fn cpu()->u64{std::fs::read_to_string("/proc/self/schedstat").unwrap().split_ascii_whitespace().next().unwrap().parse().unwrap()}
fn pss()->u64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
fn bench(new:bool,n:usize,views:usize,identical:bool){
 let renderer=SvgRenderer::new(Arc::new(())); let warm=tree(4,0); drop(renderer.parse_svg(warm.as_bytes()).unwrap());
 let sources:Vec<_>=(0..views).map(|i|tree(n,if identical{0}else{i})).collect();
 let mut memo=Memo::default();let hashes:Vec<_>=sources.iter().map(|s|memo.hash.hash_one(&**s)).collect();let b=pss();let c=cpu();let t=Instant::now();
 let parsed:Vec<Arc<ParsedAsset>>=sources.iter().cloned().zip(hashes).map(|(source,hash)|{
     if new {memo.load(source,&renderer,Some(hash)).unwrap()} else {let svg=renderer.parse_svg(source.as_bytes()).unwrap();Arc::new(ParsedAsset{source,svg})}
 }).collect();
 let ct=(cpu()-c)as f64/1e6;let wall=t.elapsed().as_secs_f64()*1e3;
 let p=pss();std::hint::black_box(&parsed);
 let owner_count=parsed.iter().map(Arc::as_ptr).collect::<std::collections::HashSet<_>>().len();
 println!("new {new} n{n} views{views} same{identical} source={} CPU {ct:.4}ms wall {wall:.4}ms anon_base {b} anon_now {p} delta {}KiB distinct {owner_count}",sources[0].len(),p-b);
 let _=std::io::stdout().flush();
}
fn verify(){
 let renderer=SvgRenderer::new(Arc::new(()));let mut memo=Memo::default();
 let mut n=0;
 for count in [1,16,128,1024]{
  let s=tree(count,0);let distinct:Arc<str>=s.as_ref().to_owned().into();
  let x=memo.load(s.clone(),&renderer,None).unwrap();
  let other=memo.load(distinct,&renderer,None).unwrap();assert!(Arc::ptr_eq(&x,&other));
  let baseline=renderer.parse_svg(s.as_bytes()).unwrap();
  for dims in [(32,32),(128,48),(640,480)] {
   let size=SvgSize::ExactSize(size(DevicePixels(dims.0),DevicePixels(dims.1)));
   let a=renderer.render_parsed(&baseline,size).unwrap();let b=renderer.render_parsed(&x.svg,size).unwrap();assert_eq!(a.size(0),b.size(0));assert_eq!(a.as_bytes(0),b.as_bytes(0));n+=1;
  }
  let weak=Arc::downgrade(&x);drop(x);drop(other);assert!(weak.upgrade().is_none());
 }
 for s in ["<svg>", "not svg"]{let s:Arc<str>=s.into();assert_eq!(memo.load(s.clone(),&renderer,None).err(),renderer.parse_svg(s.as_bytes()).err().map(|e|e.to_string()));}
 println!("{n} exact raster fixtures; owner release and malformed error checks passed");
}
fn main(){let args:Vec<_>=std::env::args().collect();if args.len()==1{verify();return;}
 bench(args[1]=="new",args[2].parse().unwrap(),args[3].parse().unwrap(),args[4]=="same");
}
