use proteus_contracts::{contracts::{ExecutionAttribution,ProcessContextProviderInput,ProcessContextProviderRequest},domain::{AgentTask,SearchQuery,MemoryQuery,new_execution_id}};
use serde_json::{Value,to_value,to_vec,from_value};
use std::{path::PathBuf,hint::black_box,time::Instant};
mod search_queries;

fn main(){
 let cwd=PathBuf::from("/workspace/project");
 let attribution=ExecutionAttribution::detached(new_execution_id());
 for (label,body,len) in [("ordinary","Implement the shell tool output parsing carefully.",256usize),("pasted-ascii","fn main(){ /* code */ }\n",1024*1024),("pasted-escaped","\"\\\0\r\t\n",1024*1024),("pasted-unicode","я🦀文\n",1024*1024)]{
  let text=format!("AlphaBeta snake_case file-tools worker_id {}",body.repeat(len/body.len()));
  let task=AgentTask::new(text,cwd.clone());
  let queries=search_queries::extract_search_queries(&task.text);
  assert_eq!(queries,vec!["AlphaBeta","snake_case","file-tools","worker_id"]);
  let requests:Vec<_>=queries.iter().map(|q|("rg_search",to_value(SearchQuery::new(*q,cwd.clone(),13).with_use_case("repo_aware_context")).unwrap())).chain(std::iter::once(("memory",to_value(MemoryQuery::new(&task.text,5)).unwrap()))).collect();
  let mut hops=[[0usize;2];2];
  for (index,(provider,meta)) in requests.iter().enumerate(){
    for mode in 0..2{
      let input=ProcessContextProviderInput{provider_id:provider.to_string(),task:if mode==0{task.clone()}else{AgentTask::new("",cwd.clone())},metadata:meta.clone()};
      let bytes=to_vec(&input).unwrap().len();
      let request=ProcessContextProviderRequest{input,attribution,skills:Default::default()};
      let wire=to_vec(&request).unwrap();
      hops[mode][usize::from(index==4)]+=bytes+wire.len();
      if *provider=="memory"{let q:MemoryQuery=from_value(request.input.metadata).unwrap();assert_eq!(q.text,task.text);}
      else{let q:SearchQuery=from_value(request.input.metadata).unwrap();assert_eq!(&q.text,queries[index]);}
    }
  }
  println!("{label} task={} query_count={} 4search_twohop_old={} hypothetical={} memory_twohop_old={} hypothetical={} saved={}",task.text.len(),queries.len(),hops[0][0],hops[1][0],hops[0][1],hops[1][1],hops[0].iter().sum::<usize>()-hops[1].iter().sum::<usize>());
 }
}
