fn make(n:usize,mode:&str)->(Vec<SessionMessageInfo>,Group,Vec<Spec>){
 let mut content=Vec::new();let mut parts=Vec::new();let mut pending=Vec::new();let mut reasoning=0;
 for i in 0..n{
  if mode!="tools"{
   content.push(json!({"type":"text","text":""}));
   content.push(json!({"type":"reasoning","text":if i%7==0{""}else{"thinking"},"time":{"created":1,"completed":if i%17==0{None}else{Some(2)}}}));
   if i%7!=0{parts.push((Part::Reasoning(reasoning),Kind::Reasoning));}reasoning+=1;
  }
  let index=content.len();
  content.push(json!({"type":"tool","id":format!("c{i}"),"name":if i%3==0{"read"}else{"shell"},"time":{"created":1,"completed":2},"state":{"status":"completed","input":{},"content":[]}}));
  parts.push((Part::Tool(index),if i%3==0{Kind::Exploration}else{Kind::Activity}));
  if i%23==0 && mode=="pending"{pending.push(Spec::Part{message:MessageKey(0),part:Part::Tool(index)});}
 }
 let row=|id:&str|json!({"id":id,"type":"assistant","agent":"build","model":{"providerID":"p","id":"m"},"time":{"created":1},"content":content});
 let list:Vec<SessionMessageInfo>=serde_json::from_value(json!([row("msg_1"),row("msg_2")])).unwrap();
 let mut group=Group::new(Kind::Activity);
 if mode=="reverse"{parts.reverse();}
 for (part,kind) in parts {
  let spec=Spec::Part{message:MessageKey(0),part};
  if kind==Kind::Activity{group.push(spec,&[])}else{group.push(spec,&[kind])}
 }
 if mode=="irregular" && n>0{
  for (key,ordinal) in [(0,0),(1,1),(1,0),(0,usize::MAX),(0,0),(1,2),(0,1),(0,1),(0,n-1)]{
   group.push(Spec::Part{message:MessageKey(key),part:Part::Reasoning(ordinal)},&[Kind::Reasoning]);
  }
  group.push(Spec::Part{message:MessageKey(0),part:Part::Tool(0)},&[]);
  group.push(Spec::Part{message:MessageKey(1),part:Part::Text(0)},&[]);
  group.push(Spec::Part{message:MessageKey(2),part:Part::Reasoning(0)},&[]);
 }
 (list,group,pending)
}
fn same(a:&Activity,b:&Activity)->bool{
 match (a,b){
  (Activity::Thought(a,b),Activity::Thought(c,d))=>std::ptr::eq(*a,*c)&&std::ptr::eq(*b,*d),
  (Activity::Tool(a),Activity::Tool(b))=>std::ptr::eq(*a,*b),_=>false
 }
}
fn summarize(items:&[Activity],files:usize,pending:bool)->(String,bool){
 if files==0 && !pending && let Some(failed)=finished_tools(items){
  let roots=items.iter().filter(|item|matches!(item,Activity::Tool(call) if parent(call).is_none())).count();
  let count=if roots==0{items.len()}else{roots};
  return (format!("Инструменты · {count} {}",if failed{"✗"}else{"✓"}),false)
 }
 activity_summary(items,files,false)
}
#[test]fn exact_activity_order(){
 for n in [0,1,4,63,64,65,127,128,129,300,1024]{
  for mode in ["mixed","pending","reverse","irregular","tools"]{
   let (list,group,pending)=make(n,mode);let index=Messages::of(&list);
   let (a,af)=activity_items::<false>(&group,index,&pending);let (b,bf)=activity_items::<true>(&group,index,&pending);
   assert_eq!(af,bf);assert_eq!(a.len(),b.len());assert!(a.iter().zip(&b).all(|(a,b)|same(a,b)),"{n} {mode}");
   assert_eq!(summarize(&a,af,!pending.is_empty()),summarize(&b,bf,!pending.is_empty()));
  }
 }
}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let n:usize=a[2].parse().unwrap();let loops:usize=a[3].parse().unwrap();let mode=&a[4];let (list,group,pending)=make(n,mode);let index=Messages::of(&list);let before=memory();let t=std::time::Instant::now();
 for _ in 0..loops{let (items,files)=if old||group.size<128{activity_items::<false>(black_box(&group),index,&pending)}else{activity_items::<true>(black_box(&group),index,&pending)};black_box(summarize(&items,files,!pending.is_empty()));}
 let elapsed=t.elapsed().as_nanos();let after=memory();println!("{elapsed} {} {} {} {}",before.0,before.1,after.0,after.1);
}
