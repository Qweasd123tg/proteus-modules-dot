use serde::Deserialize;
use std::sync::Arc;
use gpui_shared_string::SharedString;
include!("types.rs");
#[derive(Clone,Copy,Debug,Default,Deserialize,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
enum Direction{#[default]Column,Row}
#[derive(Clone,Copy,Debug,Default,Deserialize,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
enum Gap{None,#[default]Small,Medium,Large}

include!("exact-adaptive.rs");
include!("exact-native.rs");
mod old{use super::*;include!("old.rs");pub fn parse(raw:&str)->Result<Vec<String>,serde_json::Error>{let Incoming::View{root:Node::Stack{children,..},..}=serde_json::from_str(raw)?else{panic!()};Ok(children.into_iter().map(|n|{let Node::Text{text,..}=n else{panic!()};text}).collect())}}
mod new{use super::*;include!("new.rs");pub fn parse(raw:&str)->Result<Vec<TextSource>,serde_json::Error>{let Incoming::View{root:Node::Stack{children,..},..}=serde_json::from_str(raw)?else{panic!()};Ok(children.into_iter().map(|n|{let Node::Text{text,..}=n else{panic!()};text}).collect())} pub fn parse_value(v:serde_json::Value)->Vec<TextSource>{let Incoming::View{root:Node::Stack{children,..},..}=serde_json::from_value(v).unwrap()else{panic!()};children.into_iter().map(|n|{let Node::Text{text,..}=n else{panic!()};text}).collect()}}
#[test]
fn actual_double_tagged_owned_borrowed_parity() {
 let plain="plain 🦀 ".repeat(4096); let escaped="line\r\n\"quoted\" 🦀".repeat(4096);
 let wire=serde_json::json!({"type":"view","view":"text","root":{"type":"stack","children":[{"type":"text","text":plain},{"type":"text","text":escaped},{"type":"text","text":"small"}]}});
 let raw=wire.to_string();let old=old::parse(&raw).unwrap(); let new=new::parse(&raw).unwrap();
 assert!(matches!(&new[0],TextSource::Shared(_)));assert!(matches!(&new[1],TextSource::Owned(_)));assert!(matches!(&new[2],TextSource::Owned(_)));
 let value=new::parse_value(wire);assert!(value.iter().all(|t|matches!(t,TextSource::Owned(_))));assert_eq!(new,value);
 for(a,b)in old.iter().zip(&new){assert_eq!(a,b.as_str());assert_eq!(native_text(b).as_str(),a);}
 let TextSource::Shared(text)=&new[0]else{panic!()};assert_eq!(native_text(&new[0]).as_ptr(),text.as_ptr());
}
#[test]
fn owned_string_visitor_donates_allocation() {
 use serde::de::value::{StringDeserializer,Error,BorrowedStrDeserializer};
 let source="literal".repeat(10000);let ptr=source.as_ptr();let text=TextSource::deserialize(StringDeserializer::<Error>::new(source)).unwrap();
 assert!(matches!(text,TextSource::Owned(v) if v.as_ptr()==ptr));
 for n in [0,15,16383,16384,16385,65536]{let s="x".repeat(n);let v=TextSource::deserialize(BorrowedStrDeserializer::<Error>::new(&s)).unwrap();assert_eq!(v.as_str(),s);assert_eq!(matches!(v,TextSource::Shared(_)),n>=16384);}
}
#[test]
fn malformed_json_text_errors_match() {
 for bad in [r#"{"type":"text","text":1}"#,r#"{"type":"text","text":null}"#,r#"{"type":"text"}"#,r#"{"type":"text","text":"a","text":"b"}"#,r#"{"type":"text","text":"a","unexpected":true}"#,r#"{"type":"text","text":"\ud800"}"#]{let raw=format!(r#"{{"type":"view","view":"fixture","root":{{"type":"stack","children":[{bad}]}}}}"#);assert_eq!(old::parse(&raw).unwrap_err().to_string(),new::parse(&raw).unwrap_err().to_string());}
}
