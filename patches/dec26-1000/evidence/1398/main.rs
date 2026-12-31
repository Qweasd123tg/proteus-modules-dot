use std::time::Instant;
fn user(id:&str,bytes:usize)->SessionMessageInfo {
 SessionMessageInfo::User(SessionMessageUser{
 id:id.into(),text:"image".into(),files:Some(vec![PromptFileAttachment{data:PromptBase64("AAAA".repeat(bytes/4)),mime:"image/png".into(),name:Some("preview.png".into()),description:None,mention:None,source:PromptFileSource::Inline(Default::default())}]),..Default::default()
 })
}
fn item(id:&str)->MediaItem{MediaItem{id:id.into(),kind:MediaKind::Image,mime:"image/png".into(),uri:format!("media:{id}").into(),name:Some("archived.png".into()),path:None,source:None,location:None}}
fn scan(n:usize,b:Option<&str>,head:Option<&str>)->Scan{
 Scan{projection:Rc::new(()),head:head.map(str::to_owned),revert:Revert{boundary:b.map(str::to_owned),held:Vec::new()},groups:(0..n).map(|i|{let id=format!("{i:064x}");(id.clone(),Some(vec![item(&id)]))}).collect()}
}
fn page(kind:usize,n:usize,b:Option<&str>)->Page{
 let id=format!("{:064x}",n+100000);
 Page{groups:if kind==1{vec![(id.clone(),Some(vec![item(&id)]))]}else{vec![]},head:Some(id.clone()),revert:Revert{boundary:if kind==2{None}else{b.map(str::to_owned)},held:if kind==3{vec![(id.clone(),Some(vec![item(&id)]))]}else{vec![]}},next:if kind==4{None}else{Some(("next".into(),false))},found:HashSet::new()}
}
fn merge(s:&mut Scan,p:Page,new:bool){
 if new && s.projection_changes(&p){s.projection=Rc::new(())}
 s.groups.extend(p.groups);s.head=s.head.take().or(p.head);s.revert.merge(p.revert);
 if p.next.is_none(){s.revert.end(&mut s.groups)}
}
fn gallery(s:&Scan,loaded:&[SessionMessageInfo],boundary:Option<&str>)->Vec<MediaItem>{
 let live:Vec<_>=loaded.iter().rev().map(|m|(m.id(),model::message_media(m,None,false))).collect();
 let ids=live.iter().map(|(id,_)|*id).collect::<HashSet<_>>();
 arrange(&s.groups,s.head.as_deref(),boundary,vec![],live,&ids)
}
// Exact V1 selection (same source model), independently named so the
// ordinary baseline does not traverse the const-generic V2 wrapper.
fn baseline_selection(mut items:Vec<MediaItem>,item:Option<&MediaItem>)->(Vec<MediaItem>,Option<usize>){
 if items.is_empty(){return (items,None)}
 let mut sources=indexmap::IndexSet::new();
 items.retain(|entry| sources.insert(model::media_source(entry)));
 let index=match item{Some(item)=>sources.get_index_of(&model::media_source(item)),None=>sources.len().checked_sub(1)};
 items.shrink_to_fit();
 (items,index)
}
struct Viewer{items:Vec<MediaItem>,index:usize,stamp:Option<ProjectionStamp>}
impl Viewer{
 fn new(s:&Scan,rows:&[SessionMessageInfo],b:Option<&str>)->Self{let(items,index)=model::selection(gallery(s,rows,b),None);Self{items,index:index.unwrap_or(0),stamp:None}}
 fn update(&mut self,s:&Scan,rows:&[SessionMessageInfo],b:Option<&str>,r:Option<u64>,found:usize,new:bool)->bool{
 let stamp=if new{s.stamp(r,found,model::key_epoch())}else{None};
 if new&&stamp.as_ref().is_some_and(|p|self.stamp.as_ref().is_some_and(|x|x.matches(p))){return false}
 let input=gallery(s,rows,b);
 let (items,index,stamp)=if let Some(stamp)=stamp{
 let (items,index,stable)=model::selection_certified(input,self.items.get(self.index),stamp.memo());
 (items,index,stable.then_some(stamp))
 }else{let (items,index)=if new{model::selection(input,self.items.get(self.index))}else{baseline_selection(input,self.items.get(self.index))};(items,index,None)};
 if let Some(index)=index{self.items=items;self.index=index;self.stamp=stamp}else{self.stamp=None};true
 }
}
fn verify(){

 let mut count=0;
 for boundary in [None,Some("absent"),Some("live")]{
 for head in [None,Some("live"),Some("old")]{
 for seed in 0..128u32{
 let mut a=scan(3,boundary,head);let mut b=scan(3,boundary,head);
 let mut rows=vec![user("live",256),user("later",512)];
 let mut x=Viewer::new(&a,&rows,boundary);let mut y=Viewer::new(&b,&rows,boundary);
 let mut rev=0;let mut found=0;
 for i in 0..9{
 let kind=((seed>>(i%7)) as usize+i)%5;
 if i%3==1{rev+=1;rows[0]=user("live",256+i*64);}
 if i%4==1{found+=1}
 let r=(i%6!=3).then_some(rev);
 let p=page(kind,i,boundary);let q=page(kind,i,boundary);
 merge(&mut a,p,false);merge(&mut b,q,true);
 x.update(&a,&rows,boundary,r,found,false);y.update(&b,&rows,boundary,r,found,true);
 assert_eq!(x.items,y.items);assert_eq!(x.index,y.index);count+=1;
 if x.items.len()>1&&i%2==0{x.index=0;y.index=0;}
 }
 }}}
 println!("{count} exact gallery/selection steps and visible items equal")
}
fn hwm()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find_map(|s|s.strip_prefix("VmHWM:")).unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn cpu()->u64{std::fs::read_to_string("/proc/thread-self/schedstat").unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn batch(n:usize,len:usize,reps:usize,kind:usize,new:bool)->(f64,f64,usize,u64,u64){
 let mut s=scan(n,None,Some("live"));let rows=vec![user("live",len)];let mut v=Viewer::new(&s,&rows,None);v.update(&s,&rows,None,Some(1),0,new);
 let initial=hwm();let c=cpu();let t=Instant::now();let mut passes=0;
 for i in 0..reps{merge(&mut s,page(kind,i,None),new);passes+=usize::from(v.update(&s,&rows,None,Some(1),0,new));std::hint::black_box(&v.items);}
 (t.elapsed().as_nanos()as f64/reps as f64,(cpu()-c)as f64/reps as f64,passes,initial,hwm())
}
fn one_page_batch(rep:usize,kind:usize,new:bool)->(f64,f64,usize){
 let mut input=(0..rep).map(|_|{
 let s=scan(1,None,Some("live"));let rows=vec![user("live",128)];let mut v=Viewer::new(&s,&rows,None);
 // First actual scan update occurs after viewer opens. No prior stamp.
 v.stamp=None;
 (s,rows,v,page(kind,0,None))
 }).collect::<Vec<_>>();
 let c=cpu();let t=Instant::now();let mut count=0;
 for (s,rows,v,p) in &mut input {
 let p=std::mem::replace(p,page(0,0,None));
 merge(s,p,new);
 count+=usize::from(v.update(s,rows,None,Some(1),0,new));
 std::hint::black_box(&v.items);
 }
 (t.elapsed().as_nanos()as f64/rep as f64,(cpu()-c)as f64/rep as f64,count)
}
fn main(){
 let a:Vec<_>=std::env::args().collect();if a.len()==1{verify();verify_memo();println!("actual memo external/self eviction and malformed collision verified");return}
 if a[1]=="single"{let kind=a[2].parse().unwrap();let rep=a[3].parse().unwrap();for _ in 0..7 {let x=one_page_batch(rep,kind,false);let y=one_page_batch(rep,kind,false);let z=one_page_batch(rep,kind,true);let q=one_page_batch(rep,kind,false);assert_eq!(x.2,z.2);println!("wall aa {:.3} b {:.3}; cpu aa {:.3} b {:.3}; wall ns old {:.2} aa {:.2} new {:.2} old {:.2}; cpu ns old {:.2} aa {:.2} new {:.2} old {:.2}",y.0/((x.0+q.0)/2.),z.0/((x.0+q.0)/2.),y.1/((x.1+q.1)/2.),z.1/((x.1+q.1)/2.),x.0,y.0,z.0,q.0,x.1,y.1,z.1,q.1);}return}
 let n=a[2].parse().unwrap();let len=a[3].parse().unwrap();let reps=a[4].parse().unwrap();let kind=a[5].parse().unwrap();
 if a[1]=="control"{for _ in 0..7{let x=batch(n,len,reps,kind,false);let y=batch(n,len,reps,kind,false);let z=batch(n,len,reps,kind,true);let q=batch(n,len,reps,kind,false);println!("wall aa {:.3} b {:.3}; cpu aa {:.3} b {:.3}",y.0/((x.0+q.0)/2.),z.0/((x.0+q.0)/2.),y.1/((x.1+q.1)/2.),z.1/((x.1+q.1)/2.));}return}
 let v=batch(n,len,reps,kind,a[1]=="new");println!("{} {n} {len} {reps} {kind} ns={} cpu={} projections={} initial={} peak={}",a[1],v.0,v.1,v.2,v.3,v.4);
}
