#![allow(dead_code)]
mod wire;mod escape;
mod plain;
#[path="actual-plain.rs"]mod original;
use std::{hint::black_box,io::{self,Write},fs};
fn fixture(kind:&str,n:usize)->String{
 let p=match kind{"literal"=>"abcdefg log row 123 no link \n","unicode"=>"Ж🧪 東京 logs \r\n","dense"=>"\"&<>","quotes"=>"\"","controls"=>"\u{0}\u{1}\t\r\n\\\u{feff}","links"=>"text https://example.com/a?a=1&b=2 more\n","nearmiss"=>"HTTP://example.test not link \r\n",_=>"ordinary ascii"};
 let mut out=p.repeat(n.div_ceil(p.len()));out.truncate(out.floor_char_boundary(n));out
}
fn write(root:&impl serde::Serialize) {
 let mut out=io::BufWriter::with_capacity(8*1024,io::sink());
 serde_json::to_writer(&mut out,root).unwrap();out.write_all(b"\n").unwrap();out.flush().unwrap();
}
fn metrics()->String{let status=fs::read_to_string("/proc/self/status").unwrap();status.lines().filter(|s|s.starts_with("VmHWM")||s.starts_with("VmRSS")).collect::<Vec<_>>().join(" ")}
fn main(){
 let a:Vec<_>=std::env::args().collect();let mode=&a[1];let kind=&a[2];let n:usize=a[3].parse().unwrap();let loops:usize=a[4].parse().unwrap();let source=fixture(kind,n);
 if mode=="parity"{
  let root=original::render("fixture-\"",&source).unwrap();
  let alt=plain::prepare("fixture-\"",&source).unwrap();
  let old=serde_json::to_vec(&root).unwrap();let new=serde_json::to_vec(&alt).unwrap();assert_eq!(old,new,"{kind} {n}");let streaming=matches!(alt,plain::Prepared::Stream(_));
  for ack in [false,true]{assert_eq!(wire::frame(&root,ack),wire::frame(&alt,ack));}
  let frame_bytes=wire::frame(&root,true).len();
  println!("{kind} source={} html={} root={} frame_bytes={frame_bytes} stream={streaming} frame_cap_legal={}",source.len(),root["html"].as_str().unwrap().len(),old.len(),frame_bytes-1<=16*1024*1024);return
 }
 if mode=="membefore"||mode=="memafter"{
  if mode=="membefore"{let root=original::render("fixture-\"",&source).unwrap();write(&root);println!("{}",metrics());black_box(root);}else{let root=plain::prepare("fixture-\"",&source).unwrap();write(&root);println!("{}",metrics());black_box(root);}return
 }
 for _ in 0..loops {
  if mode=="before"{let root=original::render("fixture-\"",black_box(&source)).unwrap();write(&root);}
  else{let root=plain::prepare("fixture-\"",black_box(&source)).unwrap();write(&root);}
 }
}
