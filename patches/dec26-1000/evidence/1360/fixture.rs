#![allow(dead_code)]
use std::collections::HashMap;
use opencode_plugin_abi::v2::{Node,Source,PartRef};
mod old { use super::*;
#[derive(Clone, Debug)]
pub(crate) struct Held {
    pub above: Option<String>,
    pub depth: u16,
    pub nodes: u64,
    pub item: Option<(String, String)>,
}
struct Mounted{node:Node,children:Vec<Mounted>,dynamic:bool}
 pub struct Tree{nodes:Vec<Mounted>,ids:HashMap<String,Held>}
 fn find<'a>(nodes: &'a [Mounted], id: &str) -> Option<&'a Mounted> {
            nodes.iter().find_map(|node| if node.node.id() == Some(id) { Some(node) } else { find(&node.children, id) })
        }
impl Tree {
  pub fn new(n:usize,dynamic:usize,early:bool,nested:bool)->Self{
   let mut ids=HashMap::new();let mut nodes=Vec::new();
   for i in 0..n {
    let dynamic=if early {i<dynamic}else{i>=n-dynamic};
    let id=format!("card-{i:06}");
    let node=if dynamic{Node::Markdown{id:Some(id.clone()),source:Source::PartOutput(PartRef{session:"s".into(),part:id.clone()})}}
      else{Node::column(vec![]).with_id(id.clone())};
    ids.insert(id,Held{above:nested.then(||"root".to_owned()),depth:1,nodes:1,item:None,});
    nodes.push(Mounted{node,children:vec![],dynamic});
   }
   if nested{
    let dynamic=dynamic!=0;
    ids.insert("root".to_owned(),Held{above:None,depth:2,nodes:(n+1) as u64,item:None,});
    nodes=vec![Mounted{node:Node::column(vec![]).with_id("root"),children:nodes,dynamic}];
   }
   Self{ids,nodes}
  }
  #[inline(never)] pub fn query(&self,keys:&[String])->(usize,u64){
   let mut found=0;let mut held_nodes=0;
   
   for key in keys{
    let Some(held)=self.ids.get(key)else{continue};
    held_nodes+=held.nodes;
    if find(&self.nodes,key).filter(|node|node.dynamic).is_some(){found+=1;}
   }
   (found,held_nodes)
  }
 }
 }
 mod new { use super::*;
#[derive(Clone, Debug)]
pub(crate) struct Held {
    pub above: Option<String>,
    pub depth: u16,
    /// Whether the exact mounted subtree has a live tool output to re-admit.
    /// List item data is not built by this tree.
    pub dynamic: bool,
    pub nodes: u64,
    pub item: Option<(String, String)>,
}
struct Mounted{node:Node,children:Vec<Mounted>,dynamic:bool}
 pub struct Tree{nodes:Vec<Mounted>,ids:HashMap<String,Held>}
 fn find<'a>(nodes: &'a [Mounted], id: &str) -> Option<&'a Mounted> {
            nodes.iter().find_map(|node| if node.node.id() == Some(id) { Some(node) } else { find(&node.children, id) })
        }
impl Tree {
  pub fn new(n:usize,dynamic:usize,early:bool,nested:bool)->Self{
   let mut ids=HashMap::new();let mut nodes=Vec::new();
   for i in 0..n {
    let dynamic=if early {i<dynamic}else{i>=n-dynamic};
    let id=format!("card-{i:06}");
    let node=if dynamic{Node::Markdown{id:Some(id.clone()),source:Source::PartOutput(PartRef{session:"s".into(),part:id.clone()})}}
      else{Node::column(vec![]).with_id(id.clone())};
    ids.insert(id,Held{above:nested.then(||"root".to_owned()),depth:1,nodes:1,item:None,dynamic,});
    nodes.push(Mounted{node,children:vec![],dynamic});
   }
   if nested{
    let dynamic=dynamic!=0;
    ids.insert("root".to_owned(),Held{above:None,depth:2,nodes:(n+1) as u64,item:None,dynamic,});
    nodes=vec![Mounted{node:Node::column(vec![]).with_id("root"),children:nodes,dynamic}];
   }
   Self{ids,nodes}
  }
  #[inline(never)] pub fn query(&self,keys:&[String])->(usize,u64){
   let mut found=0;let mut held_nodes=0;
   
   for key in keys{
    let Some(held)=self.ids.get(key)else{continue};
    held_nodes+=held.nodes;
    if held.dynamic && find(&self.nodes,key).is_some(){found+=1;}
   }
   (found,held_nodes)
  }
 }
 }
 fn keys(n:usize,k:usize,mode:&str)->Vec<String>{
 let mut v:Vec<_>=(0..n).map(|i|format!("card-{i:06}")).collect();
 if mode=="last"{v.reverse();}
 if mode=="root"{return vec!["root".to_owned()];}
 v.truncate(k); v
}
#[test]fn exact_outcomes(){
 for n in [1,4,127,128,129,512,2048] {
  for d in [0,1,n/2,n] {
   for early in [false,true]{for nested in [false,true]{
    let a=old::Tree::new(n,d,early,nested);let b=new::Tree::new(n,d,early,nested);
    for k in [1,4,n] {for mode in ["first","last","root"]{
     let mut keys=keys(n,k,mode);keys.push("missing".into());
     assert_eq!(a.query(&keys),b.query(&keys));
    }}
   }}
  }
 }
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode=&args[1];let n:usize=args[2].parse().unwrap();let d:usize=args[3].parse().unwrap();let k:usize=args[4].parse().unwrap();let order=&args[5];let early=args[6]=="early";let nested=args[7]=="nested";let loops:usize=args[8].parse().unwrap();
 if mode=="size"{println!("{} {}",std::mem::size_of::<old::Held>(),std::mem::size_of::<new::Held>());return;}
 let keys=keys(n,k,order);
 let ns=if mode=="old" {
  let a=old::Tree::new(n,d,early,nested);let t=std::time::Instant::now();
  for _ in 0..loops{std::hint::black_box(a.query(std::hint::black_box(&keys)));}
  t.elapsed().as_nanos()
 }else{
  let b=new::Tree::new(n,d,early,nested);let t=std::time::Instant::now();
  for _ in 0..loops{std::hint::black_box(b.query(std::hint::black_box(&keys)));}
  t.elapsed().as_nanos()
 };
 println!("{ns}");
}
