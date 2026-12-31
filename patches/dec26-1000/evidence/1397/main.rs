use std::{collections::HashMap,sync::Arc,hint::black_box};
type FocusHandle=u64;
struct App;
#[derive(Clone)]
enum Node{
 Stack{children:Vec<Node>},Card{children:Vec<Node>},Fill{children:Vec<Node>},Bar{children:Vec<Node>},Split{children:Vec<Node>},Disclosure{id:String,open:bool,children:Vec<Node>},PanelEditor{children:Vec<Node>},SettingRow{id:String,control:Box<Node>},Tabs{tabs:Vec<Tab>},Sortable{items:Vec<SortableItem>},
 Picker{id:String,search:bool},Tree{id:String},Lanes{id:String},List{id:String},Diff{id:String},Terminal{id:String},Code{id:String},Input{id:String,search:bool},Text{data:String},
}
#[derive(Clone)]struct Tab{children:Vec<Node>}
#[derive(Clone)]struct SortableItem{id:String,children:Arc<[Node]>}
include!("node-method.rs");
#[derive(Default)]
struct Fields{
 disclosures:HashMap<String,bool>,
 pickers:HashMap<String,FocusHandle>,
 trees:HashMap<String,FocusHandle>,
 lanes:HashMap<String,FocusHandle>,
 lists:HashMap<String,FocusHandle>,
 diffs:HashMap<String,FocusHandle>,
 terminals:HashMap<String,FocusHandle>,
 codes:HashMap<String,Option<FocusHandle>>,
 inputs:HashMap<String,FocusHandle>,
}
#[derive(Default)]
struct DeclarativeView{fields:Fields,tabs:HashMap<String,usize>}
include!("first-control.rs");
include!("selected-tab.rs");
impl DeclarativeView{
 fn target_focus(&self,target:FocusTarget<'_>,_:&App)->Option<FocusHandle>{match target{
 FocusTarget::Input(id)=>self.fields.inputs.get(id).copied(),FocusTarget::Picker{id,search}=>self.fields.pickers.get(id).map(|f|*f+if search{100000}else{0}),FocusTarget::Tree(id)=>self.fields.trees.get(id).copied(),FocusTarget::Lanes(id)=>self.fields.lanes.get(id).copied(),FocusTarget::List(id)=>self.fields.lists.get(id).copied(),FocusTarget::Diff(id)=>self.fields.diffs.get(id).copied(),FocusTarget::Terminal(id)=>self.fields.terminals.get(id).copied(),FocusTarget::Code(id)=>self.fields.codes.get(id).copied().flatten(),}}
 fn old(&self,root:&Node,cx:&App)->Option<FocusHandle>{let mut path=String::new();(0..3).find_map(|p|self.first_control(root,&mut path,p,cx))}
 fn new(&self,root:&Node,cx:&App)->Option<FocusHandle>{
  let fields=&self.fields;
  // Each target lookup in first_control can only resolve a native field.
  // An empty group cannot acquire focus, even in a retained hidden subtree.
  let possible=[
    !fields.pickers.is_empty(),
    !fields.trees.is_empty() || !fields.lanes.is_empty() || !fields.lists.is_empty()
     || !fields.diffs.is_empty() || !fields.terminals.is_empty() || !fields.codes.is_empty(),
    !fields.inputs.is_empty(),
  ];
  let mut path=String::new();
  possible.into_iter().enumerate().find_map(|(p,possible)|{
   if possible{self.first_control(root,&mut path,p as u8,cx)}else{None}
  })
 }
}
fn cpu()->u64{let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn make(n:usize,kind:&str)->(DeclarativeView,Node){
 let mut v=DeclarativeView::default();let mut nodes=(0..n).map(|i|Node::Text{data:format!("row {i}")}).collect::<Vec<_>>();
 match kind{
  "empty"=>(),
  "path"=>{v.tabs.insert("unrelated".into(),0);},
  "late-tree"=>{nodes.push(Node::Tree{id:"tree".into()});v.fields.trees.insert("tree".into(),1);},
  "late-input"=>{nodes.push(Node::Input{id:"input".into(),search:false});v.fields.inputs.insert("input".into(),2);},
  "early-picker"=>{nodes.insert(0,Node::Picker{id:"picker".into(),search:true});v.fields.pickers.insert("picker".into(),3);},
  "hidden"=>{nodes.insert(0,Node::Disclosure{id:"disclosure".into(),open:false,children:vec![Node::Picker{id:"picker".into(),search:true}]});v.fields.pickers.insert("picker".into(),3);},
  "all"=>{nodes.push(Node::Picker{id:"picker".into(),search:true});v.fields.pickers.insert("picker".into(),3);v.fields.trees.insert("unrelated".into(),1);v.fields.inputs.insert("unrelated".into(),2);},
  _=>unreachable!()
 }
 (v,Node::Stack{children:nodes})
}
fn verify(){
 let mut v=DeclarativeView::default();let a=|id:&str|Node::Picker{id:id.into(),search:true};
 let tree=Node::Stack{children:vec![
 Node::Input{id:"input".into(),search:false},
 Node::Disclosure{id:"closed".into(),open:false,children:vec![a("hidden")]},
 Node::Tabs{tabs:vec![Tab{children:vec![Node::Tree{id:"tree".into()}]},Tab{children:vec![a("selected")]}]},
 Node::Input{id:"search".into(),search:true},
 ]};
 for mask in 0..32 {v.fields=Fields::default();if mask&1>0{v.fields.inputs.insert("input".into(),23);}if mask&2>0{v.fields.pickers.insert("hidden".into(),10);}if mask&4>0{v.fields.trees.insert("tree".into(),11);}if mask&8>0{v.fields.pickers.insert("selected".into(),33);}if mask&16>0{v.fields.inputs.insert("search".into(),100);}
 for tab in 0..2{v.tabs.insert("root.2".into(),tab);for expanded in [false,true]{v.fields.disclosures.insert("closed".into(),expanded);assert_eq!(v.old(&tree,&App),v.new(&tree,&App));}}
 }
 // Every non-picker group target must remain searchable, including a
 // readonly code field whose editor is absent.
 for i in 0..8 {
  let mut one=DeclarativeView::default();let id="native".to_owned();
  let node=match i {
   0=>{one.fields.trees.insert(id.clone(),1);Node::Tree{id}},
   1=>{one.fields.lanes.insert(id.clone(),1);Node::Lanes{id}},
   2=>{one.fields.lists.insert(id.clone(),1);Node::List{id}},
   3=>{one.fields.diffs.insert(id.clone(),1);Node::Diff{id}},
   4=>{one.fields.terminals.insert(id.clone(),1);Node::Terminal{id}},
   5=>{one.fields.codes.insert(id.clone(),Some(1));Node::Code{id}},
   6=>{one.fields.codes.insert(id.clone(),None);Node::Code{id}},
   _=>{one.fields.inputs.insert(id.clone(),1);Node::Input{id,search:false}},
  };
  let expected=if i==6{None}else{Some(1)};
  assert_eq!(one.old(&node,&App),expected);assert_eq!(one.new(&node,&App),expected);
 }
 println!("128 visibility/availability combinations and 8 target map controls exact");
}
fn main(){let a=std::env::args().collect::<Vec<_>>();if a[1]=="test"{verify();return;}let n:usize=a[2].parse().unwrap();let kind=a[3].as_str();let(v,root)=make(n,kind);assert_eq!(v.old(&root,&App),v.new(&root,&App));
let calls=(5_000_000/n.max(1)).clamp(300,50000);
let measure=|f:fn(&DeclarativeView,&Node,&App)->Option<FocusHandle>|{let t=cpu();for _ in 0..calls{black_box(f(black_box(&v),black_box(&root),&App));}(cpu()-t)as f64/1000./calls as f64};
 for i in 0..7{let(o1,o2,b)=if i%2==0{(measure(DeclarativeView::old),measure(DeclarativeView::old),measure(DeclarativeView::new))}else{let b=measure(DeclarativeView::new);let o2=measure(DeclarativeView::old);let o1=measure(DeclarativeView::old);(o1,o2,b)};println!("PAIR n{n} {kind} {o1:.6} {o2:.6} {b:.6}");}}
