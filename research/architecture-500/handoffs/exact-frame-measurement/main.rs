use serde_json::{json,Value}; use std::{hint::black_box,time::Instant};
mod compact_size;mod json_size;include!("weight.rs");
fn main(){
 for (name,unit,nrows,nbytes) in [
 ("small","hello world\n",8,128),("ordinary","fn main(){ return 7; }\n",256,8*1024),
 ("wide-plain","abcdefghijklmno",256,15*1024),
 ("wide-escaped","\0\r\t\"\\\n",256,3*1024),
 ("wide-unicode","я🦀文\n",256,12*1024)]{
 let rows:Vec<_>=(0..nrows).map(|i|json!({"id":format!("00000000-0000-4abc-82ff-{i:012}"),"role":"user","parts":[{"type":"text","text":unit.repeat(nbytes/unit.len())}]})).collect();
 let f=json!({"jsonrpc":"2.0","id":"h:1:1","method":"hook.invoke","params":{"export":{"slot":"hook","module_id":"test"},"lineage":{"root_invocation_id":"h:1:1","parent_invocation_id":null,"depth":0},"params":{"prime_history":{"cwd":"/workspace","revision":42,"start":0,"total":50_000,"messages":rows}}}});
 let s=json_size::serialized_payload_len(&f).unwrap(); assert_eq!(compact_size::compact_json_len(&f).unwrap(),s);assert_eq!(serde_json::to_vec(&f).unwrap().len(),s);
 let measured=!weight_below(&f,512*1024/6);
 let inline=s<8*1024*1024 && s<=4*1024*1024+64*1024 && weight_below(&f,2*(4*1024*1024+64*1024));
 println!("{name} size={s} weight={} measured={measured} inline={inline}",weight(&f));
 let n=if name=="small"{10000}else{100};
 for pair in 0..7{
  let mut t=[0.;3];
  for mode in [pair%3,(pair+1)%3,(pair+2)%3]{
    let start=Instant::now();
    for _ in 0..n {let value=black_box(&f); let sz=json_size::serialized_payload_len(value).unwrap();
      if mode!=2 {assert_eq!(compact_size::compact_json_len(value).unwrap(),sz);}
      black_box(sz);
    }
    t[mode]=start.elapsed().as_secs_f64()*1000./n as f64;
  }
  println!("{name} {pair} {:.6} {:.6} {:.6}",t[0],t[1],t[2]);
 }
 }
}
