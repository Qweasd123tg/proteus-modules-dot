use std::{cell::RefCell,collections::{HashMap,HashSet}};
use opencode_plugin_abi::v2::{Source,ContentRef,Node};
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub(crate) enum ImageKey {
    Content(ContentRef),
    Text(u64),
}

impl ImageKey {
    pub(crate) fn of(source: &Source) -> Option<ImageKey> {
        match source {
            Source::Content(handle) => Some(ImageKey::Content(*handle)),
            Source::Text(text) => {
                use std::hash::{Hash, Hasher};
                let mut hasher = std::collections::hash_map::DefaultHasher::new();
                text.hash(&mut hasher);
                Some(ImageKey::Text(hasher.finish()))
            }
            Source::PartOutput(_) => None,
        }
    }
}

mod old { use super::*; impl Pictures { pub(crate) fn old_keep_shown(&self, tree: &Tree) {
        let mut shown = HashSet::new();
        tree.each_image(&mut |source, _| shown.extend(ImageKey::of(source)));
        let gone: Vec<ImageKey> = self
            .held
            .borrow()
            .keys()
            .filter(|key| matches!(key, ImageKey::Text(_)) && !shown.contains(*key))
            .copied()
            .collect();
        gone.into_iter().for_each(|key| self.release(key));
    }}}

mod new { use super::*; impl Pictures { pub(crate) fn new_keep_shown(&self, tree: &Tree) {
        // With no pictures held, walking the mounted tree cannot discard any picture or charge.
        if self.held.borrow().is_empty() {
            return;
        }
        let mut shown = HashSet::new();
        tree.each_image(&mut |source, _| shown.extend(ImageKey::of(source)));
        let gone: Vec<ImageKey> = self
            .held
            .borrow()
            .keys()
            .filter(|key| matches!(key, ImageKey::Text(_)) && !shown.contains(*key))
            .copied()
            .collect();
        gone.into_iter().for_each(|key| self.release(key));
    }}}
struct Pictures{held:RefCell<HashMap<ImageKey,usize>>,released:RefCell<Vec<ImageKey>>}
impl Pictures{fn release(&self,key:ImageKey){if self.held.borrow_mut().remove(&key).is_some(){self.released.borrow_mut().push(key)}}}
struct Tree(Vec<Mounted>);
/// Exact traversal shape with actual Node variants and synthetic mounted children.
/// Excludes real widget size/effects, none are read by each_image.
struct Mounted{node:Node,children:Vec<Mounted>,list:Vec<Vec<Mounted>>}
fn each(nodes:&[Mounted],f:&mut dyn FnMut(&Mounted)){
 for node in nodes{f(node);for mounted in &node.list{each(mounted,f)}each(&node.children,f)}
}
impl Tree{fn each_image(&self,f:&mut dyn FnMut(&Source,&())){each(&self.0,&mut |node|{if let Node::Image{content,..}=&node.node{f(content,&())}})}}
fn image(content:Source)->Mounted{Mounted{node:Node::Image{id:None,content,fit:opencode_plugin_abi::v2::Fit::Contain,layout:Default::default()},children:vec![],list:vec![]}}
fn text()->Mounted{Mounted{node:Node::text(vec![opencode_plugin_abi::Span::new("status")]),children:vec![],list:vec![]}}
fn tree(n:usize,kind:&str)->Tree{let mut children=(0..n).map(|_|text()).collect::<Vec<_>>();match kind{
 "content"=>children.push(image(Source::Content(ContentRef(7)))),
 "inline"=>children.push(image(Source::Text("shown".into()))),
 "mixed"=>{children.push(image(Source::Content(ContentRef(7))));children.push(image(Source::Text("shown".into())));},
 _=>{}
}Tree(children)}
fn keys(kind:&str)->HashMap<ImageKey,usize>{let mut out=HashMap::new();if matches!(kind,"content"|"mixed"){out.insert(ImageKey::Content(ContentRef(7)),1);}if matches!(kind,"inline"|"mixed"){out.insert(ImageKey::of(&Source::Text("shown".into())).unwrap(),2);}out}
#[test]fn equality(){for n in [0,1,16,4096]{for t in ["none","content","inline","mixed"]{for k in ["none","content","inline","mixed"]{
 let tree=tree(n,t);let mut held=keys(k);if !held.is_empty(){held.insert(ImageKey::Text(99999),4);}
 let a=Pictures{held:RefCell::new(held.clone()),released:RefCell::default()};
 let b=Pictures{held:RefCell::new(held),released:RefCell::default()};
 a.old_keep_shown(&tree);b.new_keep_shown(&tree);
 assert_eq!(*a.held.borrow(),*b.held.borrow());assert_eq!(*a.released.borrow(),*b.released.borrow());
}}}}
fn main(){let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let n:usize=a[2].parse().unwrap();let k=&a[3];let loops:usize=a[4].parse().unwrap();let tree=tree(n,k);let held=keys(k);
 let p=Pictures{held:RefCell::new(held),released:RefCell::default()};
 let f=if old{Pictures::old_keep_shown}else{Pictures::new_keep_shown};
 let t=std::time::Instant::now();for _ in 0..loops{f(std::hint::black_box(&p),std::hint::black_box(&tree));}println!("{}",t.elapsed().as_nanos());
}
