use proteus_contracts::domain::{ToolCall,ToolResult};
use serde_json::json;
fn main(){
 let text="x".repeat(200000);
 let result=ToolResult::ok("id".into(),text);
 let clone=result.clone();
 assert_eq!(result,clone);assert_ne!(result.output.as_ptr(),clone.output.as_ptr());
 let call=ToolCall::new("id","edit_file",json!({"path":"file.txt","old_string":"a".repeat(1024*1024),"new_string":"b".repeat(1024*1024),"replace_all":true}));
 let clone=call.clone();assert_eq!(call,clone);
 let mut count=0;
 for k in ["old_string","new_string"]{let a=call.args[k].as_str().unwrap();let b=clone.args[k].as_str().unwrap();assert_ne!(a.as_ptr(),b.as_ptr());count+=a.len();}
 println!("result output cloned={} before-tool argument body cloned={} after-tool same argument cloned={} total per invocation={} exact wire call={}",result.output.len(),count,count,result.output.len()+count*2,serde_json::to_vec(&call).unwrap().len());
}
