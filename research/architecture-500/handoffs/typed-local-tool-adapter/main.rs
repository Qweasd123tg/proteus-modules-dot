use proteus_contracts::{
 contracts::ProcessModuleResponse,
 domain::{ToolCall,ToolResult},
 tool_support::parse_call,
};
use serde_json::{Value,json};
use std::{hint::black_box,time::Instant,fs};
fn make_call(text:&str)->ToolCall{
 let mut args=serde_json::Map::new();args.insert("path".into(),Value::String("source.txt".into()));
 args.insert("old_string".into(),Value::String(text.to_owned()));
 args.insert("new_string".into(),Value::String(text.replace('x',"y")));
 args.insert("replace_all".into(),Value::Bool(true));
 ToolCall::new("call-id","edit_file",Value::Object(args))
}
fn make_result(text:&str)->ToolResult{let mut r=ToolResult::ok("call-id".into(),text);r.metadata=json!({"tool":"read_file","path":"source.txt","total_lines":42,"returned_lines":42,"truncated":false});r}
fn ticks()->u64{let s=fs::read_to_string("/proc/self/stat").unwrap();let f=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();f[11].parse::<u64>().unwrap()+f[12].parse::<u64>().unwrap()}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode=&args[1];let unit=match args[2].as_str(){"ascii"=>"x ordinary source line\n","escaped"=>"x\"\\\t\r\n","unicode"=>"xя🦀終\n",_=>panic!()};
 let text=unit.repeat(1024*1024/unit.len());let n:usize=args[3].parse().unwrap();
 let call=make_call(&text);let result=make_result(&text);
 let wire=serde_json::to_string(&call).unwrap();let raw_result=serde_json::to_string(&result).unwrap();
 println!("fixture={} call_json={} result_json={} arg_payload={}",text.len(),wire.len(),raw_result.len(),text.len()*2);
 assert_eq!(parse_call(&wire).unwrap().args,call.args);
 let exact=serde_json::to_value(ProcessModuleResponse::new(result.clone())).unwrap();
 let decoded:ToolResult=serde_json::from_str(&raw_result).unwrap();
 assert_eq!(serde_json::to_value(ProcessModuleResponse::new(decoded)).unwrap(),exact);
 drop(wire);drop(raw_result);drop(exact);
 // Clone input in BOTH arms to exclude any ownership benefit from fixture construction.
 let go=|r:usize|match mode.as_str(){
  "request"=>{
    let input=black_box(call.clone());
    if r==2{black_box(input.args);}else{
      let call_json=serde_json::to_string(&input).unwrap();drop(input);
      let dto=parse_call(&call_json).unwrap();drop(call_json);black_box(dto.args);
    }
  },
  "reply"=>{
    let input=black_box(result.clone());
    if r==2{black_box(serde_json::to_value(ProcessModuleResponse::new(input)).unwrap());}
    else{
      let raw=serde_json::to_string(&input).unwrap();drop(input);
      let result:ToolResult=serde_json::from_str(&raw).unwrap();drop(raw);
      black_box(serde_json::to_value(ProcessModuleResponse::new(result)).unwrap());
    }
  },
  _=>panic!()
 };
 for p in 0..7{for r in [p%3,(p+1)%3,(p+2)%3]{let t=ticks();let start=Instant::now();for _ in 0..n{go(r);}println!("{mode} {} {r} {:.3} {:.3}",args[2],start.elapsed().as_secs_f64()*1000./n as f64,(ticks()-t)as f64*10./n as f64);}}
}
