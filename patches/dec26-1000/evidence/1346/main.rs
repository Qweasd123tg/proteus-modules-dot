use opencode_api::generated::{SessionID,SessionMessageAssistantTool};
use serde_json::json;
fn tool(text:&[String], id:&str, code:Option<&str>)->SessionMessageAssistantTool{
 let input=code.map_or_else(||json!({}),|c|json!({"code":c}));
 let content:Vec<_>=text.iter().map(|text| json!({"type":"text","text":text})).collect();
 serde_json::from_value(json!({"type":"tool","id":id,"name":"test","state":{"status":"completed","input":input,"content":content,"metadata":{}},"time":{"created":1,"ran":1,"completed":2}})).unwrap()
}
fn payload(size:usize,mode:&str,parts:usize)->Vec<String>{
 let line=match mode{
 "ansi"=> "\x1b[31merror line\x1b[0m β\n",
 "osc"=> "\x1b]8;;https://example.test\x07label\x1b]8;;\x07 β\n",
 _=>"plain output line β\n"};
 (0..parts).map(|_|line.repeat((size/parts).div_ceil(line.len()))).collect()
}
#[test]fn static_source_projection_and_fallback_equivalence(){
 let session=SessionID("session".into());let other=SessionID("other".into());
 let old=old::Panel::new();let new=new::Panel::new();
 let data=payload(1<<19,"ansi",4);let a=tool(&data,"c",Some("const a = 1;"));
 let mut changed=data.clone();changed[2].push_str("last");let b=tool(&changed,"c",Some("const a = 1;"));
 let c=tool(&data,"other",None);
 for (rev,hint,tool,sess,width,failed,code_mode) in [
 (Some(0),false,&a,&session,80,false,true),
 (Some(1),true,&a,&session,80,false,true),
 (Some(2),true,&a,&session,80,false,true),
 (Some(4),true,&b,&session,80,false,true),
 (Some(5),false,&b,&session,70,false,true),
 (Some(6),true,&b,&session,70,true,true),
 (Some(7),true,&c,&session,70,false,false),
 (Some(8),true,&a,&other,70,false,true),
 (None,true,&b,&session,80,false,true),
 (Some(9),true,&a,&other,70,false,true),
 ] {
 old.update(sess,rev,hint,tool,width,failed,code_mode);
 new.update(sess,rev,hint,tool,width,failed,code_mode);
 assert_eq!(old.snapshot(),new.snapshot());
 }
}
fn main(){
 let args:Vec<_>=std::env::args().collect();let mode=&args[1];let size=args[2].parse().unwrap();let kind=&args[3];let parts=args[4].parse().unwrap();let loops:usize=args[5].parse().unwrap();let scenario=&args[6];
 let session=SessionID("session".into());let data=payload(size,kind,parts);let a=tool(&data,"c",None);
 let mut changed=data.clone();changed[0].push('z');let b=tool(&changed,"c",None);
 let ns=if mode=="old"{
 let panel=old::Panel::new();panel.update(&session,Some(0),false,&a,80,false,false);
 let t=std::time::Instant::now();
 for i in 1..=loops{let tool=if scenario=="changed"&&i%2==1{&b}else{&a}; let rev=if scenario=="gap"{i as u64*2}else{i as u64};panel.update(&session,Some(rev),scenario=="stable"||scenario=="gap",tool,80,false,false);}
 let ns=t.elapsed().as_nanos(); std::hint::black_box(panel.snapshot());ns
 } else{
 let panel=new::Panel::new();panel.update(&session,Some(0),false,&a,80,false,false);
 let t=std::time::Instant::now();
 for i in 1..=loops{let tool=if scenario=="changed"&&i%2==1{&b}else{&a}; let rev=if scenario=="gap"{i as u64*2}else{i as u64};panel.update(&session,Some(rev),scenario=="stable"||scenario=="gap",tool,80,false,false);}
 let ns=t.elapsed().as_nanos(); std::hint::black_box(panel.snapshot());ns
 };
 println!("{ns}");
}
