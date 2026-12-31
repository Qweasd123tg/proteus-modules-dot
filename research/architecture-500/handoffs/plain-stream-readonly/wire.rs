use serde::Serialize;
use serde_json::{Value,json};
#[derive(Serialize)]
pub(super) struct ContentRender<'a> {
    request_id: Option<&'a str>,
}

#[derive(Serialize)]
#[serde(tag = "type", rename = "view")]
struct View<'a, T> {
    session_dir: Option<&'a str>,
    view: &'a str,
    root: &'a T,
    #[serde(skip_serializing_if = "Option::is_none")]
    title: Option<&'a str>,
    sequence: u64,
    source_revision: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    content_render: Option<ContentRender<'a>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    keys: Option<Value>,
}


pub fn frame(root:&impl Serialize,ack:bool)->Vec<u8>{
 let mut bytes=serde_json::to_vec(&View{session_dir:Some("/fixture/session"),view:"fixture-\"",root,title:None,sequence:7,source_revision:Some(2),content_render:ack.then_some(ContentRender{request_id:Some("request-7")}),keys:Some(json!({}))}).unwrap();
 bytes.push(b'\n');bytes
}
