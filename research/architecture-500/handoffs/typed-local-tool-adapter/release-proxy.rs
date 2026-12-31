use serde_json::{Value,json};
use std::{fs,hint::black_box,time::Instant};
fn ticks()->u64{let s=fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode=&args[1];let unit=match args[2].as_str(){"ascii"=>"x ordinary source line\n","escaped"=>"x\"\\\t\r\n","unicode"=>"xя🦀終\n",_=>panic!()};
 let text=unit.repeat(1024*1024/unit.len());let n:usize=args[3].parse().unwrap();
 let value=if mode=="request"{json!({"id":"call-id","name":"edit_file","args":{"path":"source.txt","old_string":text,"new_string":text.replace('x',"y"),"replace_all":true},"surface":"function","raw_arguments":null})}
 else {json!({"call_id":"call-id","ok":true,"output":text,"content":[],"error":null,"metadata":{"tool":"read_file","path":"source.txt","total_lines":42,"returned_lines":42,"truncated":false}})};
 let wire=serde_json::to_string(&value).unwrap();println!("fixture={} wire={}",text.len(),wire.len());assert_eq!(serde_json::from_str::<Value>(&wire).unwrap(),value);drop(wire);
 let go=|r:usize|{
    let v=black_box(value.clone());
    if r==2{black_box(v);}
    else{let raw=serde_json::to_string(&v).unwrap();drop(v);let decoded:Value=serde_json::from_str(&raw).unwrap();drop(raw);black_box(decoded);}
 };
 for p in 0..7{for r in [p%3,(p+1)%3,(p+2)%3]{let t=ticks();let start=Instant::now();for _ in 0..n{go(r);}println!("{mode} {} {r} {:.4} {:.4}",args[2],start.elapsed().as_secs_f64()*1000./n as f64,(ticks()-t)as f64*10./n as f64);}}
}
