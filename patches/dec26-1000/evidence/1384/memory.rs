mod format;
mod cache;
use cache::Cache;
use gpui_shared_string::SharedString;
use proteus_contracts::app_protocol::{AppApprovalRequest,AppPendingRequests};
use proteus_contracts::domain::ToolCall;
use std::sync::Arc;
use std::hint::black_box;
fn mem()->u64{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|x|x.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse().unwrap()}
fn pending(n:usize)->Arc<AppPendingRequests>{
 let mut r=AppPendingRequests::new(uuid::Uuid::from_u128(1),"stream".into());
 for (id,text) in [("visible","x".repeat(n)),("unrelated","z".repeat(n*3))]{r.approvals.push(AppApprovalRequest::new(id.into(),ToolCall::new(id,"shell",serde_json::json!({"command":text})),"/fixture".into(),String::new(),None));}r.into()
}
fn main(){
 let n=std::env::args().nth(2).unwrap().parse().unwrap();
 let p=pending(n);let weak=Arc::downgrade(&p);let s=p.approvals[0].call.args["command"].as_str().unwrap();let baseline=mem();
 let mut hold=None;
 let old=if std::env::args().nth(1).unwrap()=="new" {
  let c=Cache::new(&p,0,s);let t=c.body();hold=Some(c);t.full
 }else{SharedString::from(s)};
 let first=mem();
 let next=if let Some(c)=&hold{c.body().full}else{SharedString::from(s)};
 let overlap=mem();black_box((&old,&next)); drop(p);assert!(weak.upgrade().is_none());let pending_gone=mem();
 assert_eq!(old.as_str(),next.as_str());drop(old);drop(next);drop(hold);let folded=mem();
 println!("{baseline},{first},{overlap},{pending_gone},{folded}");
}
