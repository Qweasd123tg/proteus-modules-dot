use serde::Deserialize;
use gpui_shared_string::SharedString;
use std::{sync::{Arc,Weak},cell::{RefCell,OnceCell},hint::black_box};
const PEEK_LINES:usize=12;
const PEEK_BYTES:usize=2000;
include!("bounded.rs");
fn pss()->u64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_ascii_whitespace().nth(1).unwrap().parse().unwrap()}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn wire(n:usize,bytes:usize,kind:&str)->String{
 let source=match kind{"ascii"=>"a".repeat(bytes),"lines"=> "a bcdefgh qwerty uiop asdf ghjkl zxcv bnm\r\n".repeat(bytes/43),"escaped"=> "a\t\"\\b\n模型🦀".repeat(bytes/17),_=>unreachable!()};
 let json=serde_json::json!({"type":"code","id":"code","text":source,"language":"text","embedded":true}).to_string();
 "[".to_owned()+&std::iter::repeat_n(json,n).collect::<Vec<_>>().join(",")+"]"
}
macro_rules! run{
 ($mode:ident,$ty:ty,$n:expr,$bytes:expr,$kind:expr,$route:expr)=>{
 let raw=wire($n,$bytes,$kind);let base=pss();
 let t=cpu();
 let nodes:Vec<Node>=if $route=="value"{let v:serde_json::Value=serde_json::from_str(&raw).unwrap();serde_json::from_value(v).unwrap()}else{serde_json::from_str(&raw).unwrap()};
 let parse=(cpu()-t)as f64/1e6;drop(raw);let parsed=pss();
 let t=cpu();
 let mut plain:Vec<Plain>=nodes.iter().map(|n|{let Node::Code{text,..}=n;Plain::new(text)}).collect();
 let mount=(cpu()-t)as f64/1e6;let mounted=pss();
 let t=cpu();for _ in 0..100{for p in plain.iter().take(8){black_box(p.preview());}}
 let draw=(cpu()-t)as f64/1e6/(100.0*($n.min(8) as f64)); // fixed below
 for (node,p) in nodes.iter().zip(&plain){let Node::Code{text,..}=node;let (prefix,_)=bounded_prefix(text,PEEK_LINES,PEEK_BYTES);assert_eq!(p.preview().as_str(),prefix.trim_end());assert_eq!(p.copy().as_str(),text.as_str());}
 let raw=wire($n,$bytes,$kind);let fresh:Vec<Node>=serde_json::from_str(&raw).unwrap();drop(raw);let t=cpu();drop(nodes);
 for (p,node) in plain.iter_mut().zip(&fresh){let Node::Code{text,..}=node;p.set_source(text);}
 let refresh=(cpu()-t)as f64/1e6;let refreshed=pss();
 let t=cpu();let clip=plain[0].copy().to_string();let copy=(cpu()-t)as f64/1e6;let Node::Code{text,..}=&fresh[0];assert_eq!(clip,text.as_str());
 println!("{} n{} bytes{} {} {} base{} parsed{} mounted{} refreshed{} parse{:.4} mount{:.4} draw{:.6} refresh{:.4} copy{:.4}",stringify!($mode),$n,$bytes,$kind,$route,base,parsed,mounted,refreshed,parse,mount,draw,refresh,copy);
 black_box((&fresh,&plain,&clip));
 }}
mod old{use super::*;include!("old-node.rs");include!("old-plain.rs");
 pub fn run(n:usize,bytes:usize,kind:&str,route:&str){run!(old,String,n,bytes,kind,route);}
}
mod new{use super::*;include!("new-node.rs");include!("new-plain.rs");
 pub fn run(n:usize,bytes:usize,kind:&str,route:&str){run!(new,Arc<String>,n,bytes,kind,route);}
}
fn main(){let a=std::env::args().collect::<Vec<_>>();let(n,b)=(a[2].parse().unwrap(),a[3].parse().unwrap());
if a[1]=="old"{old::run(n,b,&a[4],&a[5]);}else{new::run(n,b,&a[4],&a[5]);}}
