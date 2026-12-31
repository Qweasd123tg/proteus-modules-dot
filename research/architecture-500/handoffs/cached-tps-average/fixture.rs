mod sample;
use proteus_extension::{Value,json};
use std::hint::black_box;
fn fixture(n:usize)->(Value,(u128,u128),(u128,u128)){
 let mut all=(0u128,0u128);let mut selected=(0u128,0u128);
 let entries=(0..n).map(|i|{
  let direct=i%7!=0;let complete=i%11!=0;let valid_usage=i%13!=0;let elapsed=if i%17==0{0}else{1000+(i%500)as i64};let output=(i%1000)as u32;
  let provider=if i%3==0{"fixture-other"}else{"fixture-selected"};let model=if i%5==0{"helper"}else{"model-id"};
  let started=1_900_000_000_000i64+i as i64*2000;let usable=direct&&complete&&valid_usage&&elapsed>0;
  if usable{all.0+=output as u128;all.1+=elapsed as u128;if provider=="fixture-selected"&&model=="model-id"{selected.0+=output as u128;selected.1+=elapsed as u128;} }
  json!({"exchange_id":format!("00000000-0000-4000-8000-{i:012x}"),"turn_id":"00000000-0000-4000-8000-000000000123","model":{"provider":provider,"model":model},"origin":if direct{"direct"}else{"auxiliary"},"started_at_ms":started,"finished_at_ms":started+elapsed,"status":if complete{"completed"}else{"error"},"finish_reason":if complete{"stop"}else{"error"},"usage":if valid_usage{json!({"input_tokens":4096,"output_tokens":output,"cached_input_tokens":2048,"cache_creation_input_tokens":null,"reasoning_output_tokens":32})}else{Value::Null},"message_count":45,"tool_count":9,"reasoning_effort":"high","max_output_tokens":4096})
 }).collect::<Vec<_>>();
 (json!({"session_id":"00000000-0000-4000-8000-000000000001","revision":n,"latest_turn_id":"00000000-0000-4000-8000-000000000123","requests":entries}),all,selected)
}
fn check(v:&Value,sel:Option<&sample::Model>,sum:(u128,u128))->usize{
 let expected=(sum.1>0).then(||sum.0 as f64*1000./sum.1 as f64);
 let a=sample::mean(v,sel).unwrap();assert_eq!(a,expected);
 let wire=serde_json::to_vec(&json!({"output_tokens":sum.0.to_string(),"elapsed_ms":sum.1.to_string()})).unwrap();
 let d:Value=serde_json::from_slice(&wire).unwrap();let t=d["output_tokens"].as_str().unwrap().parse::<u128>().unwrap();let e=d["elapsed_ms"].as_str().unwrap().parse::<u128>().unwrap();let b=(e>0).then(||t as f64*1000./e as f64);assert_eq!(a,b);wire.len()
}
fn main(){let arg=std::env::args().nth(1).unwrap().parse().unwrap();let (v,all,selected)=fixture(arg);let bytes=serde_json::to_vec(&v).unwrap();drop(v);let start=std::time::Instant::now();let decoded:Value=serde_json::from_slice(&bytes).unwrap();let parse=start.elapsed();let start=std::time::Instant::now();let accounted=serde_json::to_writer(std::io::sink(),&decoded).unwrap();let account=start.elapsed();black_box(accounted);let model=sample::Model{provider:"fixture-selected".into(),name:"model-id".into()};let start=std::time::Instant::now();let compact=check(&decoded,Some(&model),selected);let mean=start.elapsed();let compact_all=check(&decoded,None,all);println!("rows={} bytes={} budget={} selected_compact={} all_compact={} parse_us={} count_sink_us={} mean_us={} all={:?} selected={:?}",arg,bytes.len(),16*1024*1024,compact,compact_all,parse.as_micros(),account.as_micros(),mean.as_micros(),all,selected);}
#[test]
fn compact_pair_preserves_zero_none_and_wide_totals(){
 let r=|start:i64,end:i64,out:Value,origin:&str,status:&str|json!({"origin":origin,"status":status,"started_at_ms":start,"finished_at_ms":end,"model":{"provider":"fixture-selected","model":"model-id"},"usage":{"output_tokens":out}});
 assert_eq!(sample::mean(&Value::Null,None),None);
 assert_eq!(sample::mean(&json!({"requests":null}),None),Some(None));
 assert_eq!(sample::mean(&json!({"requests":[]}),None),Some(None));
 check(&json!({"requests":[r(0,1,json!(0),"direct","completed")]}),None,(0,1));
 check(&json!({"requests":[r(0,0,json!(0),"direct","completed"),r(i64::MIN,i64::MAX,json!(5),"direct","completed"),r(0,3,json!(9),"auxiliary","completed"),r(0,3,json!(9),"direct","error"),r(0,3,Value::Null,"direct","completed")]}),None,(0,0));
 check(&json!({"requests":[r(0,i64::MAX,json!(u64::MAX),"direct","completed"),r(0,i64::MAX,json!(u64::MAX),"direct","completed"),r(0,i64::MAX,json!(u64::MAX),"direct","completed")]}),None,(u128::from(u64::MAX)*3,u128::from(i64::MAX as u64)*3));
}
