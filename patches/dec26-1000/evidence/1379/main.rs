use gpui::{TestAppContext, AppContext, TestDispatcher, Entity, Subscription};
use std::{collections::HashMap,hint::black_box};
include!("memo.rs");

enum Node {
    Stack(Vec<Node>),
    Code,
    Rich(String),
    Unknown,
}
impl Node {
    fn any(&self, test: &mut impl FnMut(&Node)->bool)->bool{
        if test(self){return true;}
        match self{Self::Stack(nodes)=>nodes.iter().any(|node|node.any(test)), _=>false}
    }
    fn find<'a>(&'a self, test:&mut impl FnMut(&'a Node)->bool)->Option<&'a Node>{
        if test(self){return Some(self)}
        match self{Self::Stack(nodes)=>nodes.iter().find_map(|node|node.find(test)), _=>None}
    }
    fn empty(&self)->bool{matches!(self,Node::Stack(nodes) if nodes.is_empty())}
}
type Fields=HashMap<String,Entity<TextViewState>>;
fn old(memo:&Cell<bool>,root:&Node,fields:&Fields,cx:&App,scans:&Cell<usize>)->bool{
    if memo.get(){return true}
    scans.set(scans.get()+1);
    let ready=!root.empty()&&!root.any(&mut |node| match node{
        Node::Unknown=>true,
        Node::Rich(id)=>fields.get(id).is_none_or(|text|!text.read(cx).is_ready()),
        _=>false
    });
    memo.set(ready);
    ready
}
fn new(memo:&ReadyTree,root:&Node,fields:&Fields,cx:&App,scans:&Cell<usize>)->bool{
    if memo.ready.get(){return true}
    if memo.blocked(cx){return false}
    scans.set(scans.get()+1);
    if root.empty(){return false}
    let blocked=root.find(&mut |node|match node{
        Node::Unknown=>true,
        Node::Rich(id)=>fields.get(id).is_none_or(|text|!text.read(cx).is_ready()),
        _=>false
    });
    if let Some(Node::Rich(id))=blocked {
        if let Some(text)=fields.get(id){memo.remember(text.downgrade())}
    }
    let ready=blocked.is_none();
    memo.ready.set(ready);
    ready
}
fn cpu()->u64 {
    let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
    t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64
}
fn shape(n:usize)->Node{
 let text=std::fs::read_to_string(format!("w-readiness/root-{n}.tsv")).unwrap();
 Node::Stack(text.lines().map(|line|{let (kind,id)=line.split_once('\t').unwrap();if kind=="rich_text"{Node::Rich(id.into())}else{Node::Code}}).collect())
}
fn fields(root:&Node, cx:&mut App)->Fields{
 let mut ids=Vec::new();
 root.any(&mut |n|{if let Node::Rich(id)=n{ids.push(id.clone())};false});
 let mut fields=HashMap::with_capacity(ids.len());
 let last=ids.pop().unwrap();
 for id in ids{
    fields.insert(id,cx.new(|cx|TextViewState::html("<p>Previously prepared text.</p>",cx)));
 }
 let large=format!("<p>{}</p>","Final large section of a streamed response. ".repeat(4000));
 fields.insert(last,cx.new(|cx|TextViewState::html(&large,cx)));
 fields
}
fn benchmark(root:&Node,fields:&Fields,cx:&App,polls:usize,ready:bool,n:usize){
 let before=Cell::new(0); let after=Cell::new(0);
 let ref_memo=Cell::new(false);let new_memo=ReadyTree::default();
 assert_eq!(old(&ref_memo,root,fields,cx,&before),ready,"old n={n}");
 assert_eq!(new(&new_memo,root,fields,cx,&after),ready,"new n={n}");
 let run=|candidate:bool|{
    let oldmemo=Cell::new(false);let newmemo=ReadyTree::default();
    let scans=Cell::new(0); 
    if candidate{assert_eq!(new(&newmemo,root,fields,cx,&scans),ready);}else{assert_eq!(old(&oldmemo,root,fields,cx,&scans),ready);}
    scans.set(0);
    let c=cpu();
    for _ in 0..polls{
     let output=if candidate{new(black_box(&newmemo),black_box(root),black_box(fields),cx,&scans)}else{old(black_box(&oldmemo),black_box(root),black_box(fields),cx,&scans)};
     assert_eq!(black_box(output),ready);
    }
    ((cpu()-c)as f64/polls as f64,scans.get())
 };
 for i in 0..7{
   let(x,y,z)=if i%2==0{(run(false),run(false),run(true))}else{let z=run(true);(run(false),run(false),z)};
   println!("n={n} ready={ready} polls={polls} A={x:?} A={y:?} B={z:?}");
 }
 let rounds=if n<100{10000}else{256};
 let fresh=|candidate:bool|{
   let oldmemo=Cell::new(false); let mut newmemo=ReadyTree::default();
   let scans=Cell::new(0); let c=cpu();
   for _ in 0..rounds {
     let result=if candidate {
       newmemo.reset();new(black_box(&newmemo),black_box(root),black_box(fields),cx,&scans)
     } else {
       oldmemo.set(false);old(black_box(&oldmemo),black_box(root),black_box(fields),cx,&scans)
     };
     assert_eq!(black_box(result),ready);
   }
   ((cpu()-c)as f64/rounds as f64, scans.get())
 };
 for i in 0..5 {
   let(x,y,z)=if i%2==0{(fresh(false),fresh(false),fresh(true))}else{let z=fresh(true);(fresh(false),fresh(false),z)};
   println!("FRESH n={n} ready={ready} polls={rounds} A={x:?} A={y:?} B={z:?}");
 }
}
fn main(){
 let p=gpui_platform_linux::current_platform(true);
 let mut app=TestAppContext::build_with_text_system(TestDispatcher::new(0),None,p.text_system());
 app.update(gpui_base::init);
 for n in [0,20,100,500,1000]{
    let root=shape(n);
    let fields=app.update(|cx|fields(&root,cx));
    app.update(|cx|benchmark(&root,&fields,cx,if n<=20{20000}else{2000},false,n));
    app.run_until_parked();
    app.update(|cx|benchmark(&root,&fields,cx,100000,true,n));
    drop(fields);
    app.run_until_parked();
 }
 // Real native pending state, weak identity, root revision and replacement.
 let large=format!("<p>{}</p>","pending large parse".repeat(10000));
 let (root,mut fields,mut memo,old_witness)=app.update(|cx|{
   let root=Node::Rich("same".into());
   let pending=cx.new(|cx|TextViewState::html(&large,cx));
   assert!(!pending.read(cx).is_ready());
   let old_witness=pending.downgrade();
   let mut fields=Fields::new();fields.insert("same".into(),pending);
   let memo=ReadyTree::default();let scans=Cell::new(0);
   assert!(!new(&memo,&root,&fields,cx,&scans));
   assert!(!new(&memo,&root,&fields,cx,&scans));assert_eq!(scans.get(),1);
   // Objective native replacement readiness, same wire id but new entity.
   let replacement=cx.new(|cx|TextViewState::html("<p>new committed source</p>",cx));
   assert!(replacement.read(cx).is_ready());
   fields.insert("same".into(),replacement);
   let mut memo=memo;memo.reset();
   assert!(new(&memo,&root,&fields,cx,&scans));
   (root,fields,memo,old_witness)
 });
 app.run_until_parked();
 assert!(old_witness.upgrade().is_none(),"weak witness cannot retain replaced entity");
 app.update(|cx|{
   let scans=Cell::new(0);
   assert!(new(&memo,&root,&fields,cx,&scans));
   let state=fields["same"].clone();
   state.update(cx,|state,cx|state.set_text(&large,cx));
   assert!(state.read(cx).is_ready(),"old committed document remains ready during replacement");
   memo.observed(||state.read(cx).is_ready());
   assert!(new(&memo,&root,&fields,cx,&scans));
   // A missing field must not remain negatively cached after preparation.
   memo.reset();fields.remove("same");assert!(!new(&memo,&root,&fields,cx,&scans));assert!(memo.pending.take().is_none());
   let state=cx.new(|cx|TextViewState::html("<p>prepared</p>",cx));fields.insert("same".into(),state);
   memo.reset();assert!(new(&memo,&root,&fields,cx,&scans));
   memo.reset();assert!(!new(&memo,&Node::Unknown,&fields,cx,&scans));
   memo.reset();assert!(!new(&memo,&Node::Stack(vec![]),&fields,cx,&scans));
   memo.reset();let duplicate=Node::Stack(vec![Node::Rich("same".into()),Node::Rich("same".into())]);
   assert!(new(&memo,&duplicate,&fields,cx,&scans));
 });
 struct Holder {memo:ReadyTree, state:Entity<TextViewState>, seen:usize, _observe:Subscription}
 let holder=app.update(|cx|{
   let state=cx.new(|cx|TextViewState::html(&large,cx));
   assert!(!state.read(cx).is_ready());
   cx.new(|cx|{
      let observe=cx.observe(&state,|holder:&mut Holder,state,cx|{
        holder.seen+=1;
        holder.memo.observed(||state.read(cx).is_ready());
        cx.notify();
      });
      Holder{memo:ReadyTree::default(),state,seen:0,_observe:observe}
   })
 });
 app.update(|cx|{
    let holder=holder.read(cx);let state=holder.state.clone();let fields=Fields::from([("pending".into(),state)]);
    assert!(!new(&holder.memo,&Node::Rich("pending".into()),&fields,cx,&Cell::new(0)));
 });
 app.run_until_parked();
 app.update(|cx|{
    let holder=holder.read(cx);assert!(holder.seen>0,"actual GPUI readiness notification");
    let state=holder.state.clone();let fields=Fields::from([("pending".into(),state)]);
    assert!(new(&holder.memo,&Node::Rich("pending".into()),&fields,cx,&Cell::new(0)));
 });
 println!("native revision/replacement/missing/unknown/empty/duplicate/weak witness/observer controls passed");
}
