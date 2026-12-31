#![allow(dead_code)]
mod page_gate;mod encoded_byte_budget;mod encoded_json_string;mod sdk_charge;mod git_charge;
use serde_json::{Value,json};
use std::hint::black_box;
fn data(kind:&str,size:usize)->Value{
 if kind=="actual" {
 let patch=std::fs::read_to_string("http-charge-receipt-readonly/fixture/actual.patch").unwrap();
 assert!(patch.len()<=512*1024);
 return json!({"path":"src/测试.rs","kind":"text","patch":patch,"revision":"r1"});
 }
 let phrase=match kind{"rich"=>"+ escaped \" \\\t雪\n","plain"=>"x","controls"=>"\u{0}\u{1}\u{7}\u{8}\t\n\u{b}\u{c}\r\u{1f}","crlf"=>"+row\r\n","other"=>"+line\n","sparse"=>"abcdefghijklmnopqrstuvwxyz\n",_=>"+hello\n"};
 let patch=phrase.repeat(size.div_ceil(phrase.len()));
 let mut raw=if kind=="other"{json!({"other":patch.clone(),"patch":patch,"path":"src/测试.rs","kind":"text","revision":"r1"})}else{json!({"path":"src/测试.rs","patch":patch,"kind":"text","revision":"r1","added":100,"deleted":2})};
 if kind=="wide"{for i in 0..33{raw[format!("field-{i:02}")]=json!(i);}}
 if kind=="invalid"{raw["patch"]=json!(7);}
 if kind=="absent"{raw.as_object_mut().unwrap().remove("patch");}
 raw
}
fn candidate(raw:&Value,limit:usize,page:bool)->(usize,Option<usize>,Option<usize>){
 let receipt=sdk_charge::response_receipt(raw).unwrap();
 let patch=receipt.field.and_then(|(index,bytes)|raw.as_object()?.iter().nth(index).filter(|(key,_)|*key=="patch").map(|_|bytes));
 if let Some(patch)=patch {
  return if receipt.total<=limit {(receipt.total,Some(receipt.total),Some(patch))}else{(receipt.total,None,None)};
 }
 let mut patch=None;
 let admitted=git_charge::encoded_patch_response_bytes(raw,limit,&mut patch);
 if page&&admitted.is_some()&&patch.is_none(){patch=Some(raw["patch"].as_str().map_or(2,|s|encoded_json_string::length(s,usize::MAX).unwrap()));}
 (receipt.total,admitted,patch)
}
fn original(raw:&Value,limit:usize,page:bool)->(usize,Option<usize>,Option<usize>){
 let charge=sdk_charge::response_bytes(raw).unwrap();
 let mut patch=None;
 let admitted=git_charge::encoded_patch_response_bytes(raw,limit,&mut patch);
 if page&&admitted.is_some()&&patch.is_none(){patch=Some(raw["patch"].as_str().map_or(2,|s|encoded_json_string::length(s,usize::MAX).unwrap()));}
 (charge,admitted,patch)
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode=&args[1];let kind=&args[2];let size:usize=args[3].parse().unwrap();let loops:usize=args[4].parse().unwrap();let page=args[5]=="page";let raw=data(kind,size);
 if mode=="page_gate"{
 let entry=json!({"path":"src/测试.rs","status":"modified"});
 let h=page_gate::diff_info(&raw,Some(&entry));
 let cost=serde_json::to_vec(&h).unwrap().len()+32;
 let a=original(&raw,8*1024*1024,true).2.unwrap();
 let b=candidate(&raw,8*1024*1024,true).2.unwrap();
 assert_eq!(a,b);
 let fit=|left,charge|page_gate::fit_header(left,&h).and_then(|left|left.checked_sub(charge));
 for left in [0,1,cost-1,cost,cost+a-1,cost+a,cost+a+1,4*1024*1024]{assert_eq!(fit(left,a),fit(left,b));}
 let page=|charge|{let mut left=4*1024*1024usize;let mut count=0;for _ in 0..40{let Some(next)=fit(left,charge)else{break};left=next;count+=1;}(count,left)};
 assert_eq!(page(a),page(b));println!("actual page header_bytes_with_reserve={cost} patch_charge={a} count_and_remaining={:?}",page(a)); return;
 }
 if mode=="parity"{
  let exact=serde_json::to_vec(&raw).unwrap().len();
  for lim in [0,1,exact.saturating_sub(1),exact,exact+1,8*1024*1024,usize::MAX]{
   let a=original(&raw,lim,true);let b=candidate(&raw,lim,true);
   assert_eq!(a,b,"{kind} {lim}");
   assert_eq!(a.0,exact);
   // The single-file owner does not need patch charge until Page first uses it.
   let a=original(&raw,lim,false);let b=candidate(&raw,lim,false);
   assert_eq!((a.0,a.1),(b.0,b.1));
   if let Some(b)=b.2{assert_eq!(a.2,Some(b));}
  }
  println!("kind={kind} requested={size} patch={} encoded={exact} charge={:?}",raw["patch"].as_str().map_or(0,str::len),sdk_charge::response_receipt(&raw).unwrap());return
 }
 let limit=8*1024*1024-20;
 for _ in 0..loops{
  if mode=="before"{black_box(original(black_box(&raw),limit,page));}else{black_box(candidate(black_box(&raw),limit,page));}
 }
}
