use serde::Deserialize;
fn decode<T:serde::de::DeserializeOwned>(bytes:&[u8], repair:bool)->Result<T,String>{
 let parse=|bytes:&[u8]|T::deserialize(&mut serde_json::Deserializer::from_slice(bytes));
 let v=parse(bytes);
 let v=if repair {v.or_else(|error|opencode_api_types::de::well_formed(bytes).map_or(Err(error),|bytes|parse(&bytes)))}else{v};
 v.map_err(|e|e.to_string())
}
fn extract(mut value:Value)->Result<Value,String>{value.get_mut("data").filter(|data|data.get("info").is_some_and(Value::is_object)&&data.get("messages").is_some_and(Value::is_array)).map(Value::take).ok_or("malformed envelope".into())}
fn old<const T:bool,const U:bool>(bytes:&[u8],repair:bool)->Result<Value,String>{extract(decode::<before::MarkdownExport<0,T,U>>(bytes,repair)?.0)}
fn new<const T:bool,const U:bool>(bytes:&[u8],repair:bool)->Result<Value,String>{extract(decode::<after::MarkdownExport<0,T,U>>(bytes,repair)?.0)}
fn render(v:Result<Value,String>,thinking:bool,tools:bool)->Result<String,String>{v.map(|v|written(|out|markdown(v,thinking,tools,out)).unwrap())}
fn check(bytes:&[u8]){
 fn one<const T:bool,const U:bool>(bytes:&[u8],repair:bool){
  let a=render(old::<T,U>(bytes,repair),T,U);let b=render(new::<T,U>(bytes,repair),T,U);
  assert_eq!(a,b,"raw={}, repair={repair}",String::from_utf8_lossy(bytes));
  let baseline=decode::<Value>(bytes,repair).and_then(extract);
  assert_eq!(render(baseline,T,U),b,"baseline raw={}, repair={repair}",String::from_utf8_lossy(bytes));
 }
 for repair in [false,true]{one::<true,true>(bytes,repair);one::<true,false>(bytes,repair);one::<false,true>(bytes,repair);one::<false,false>(bytes,repair);}
}
fn check_all(){
 use serde_json::json;
 for raw in [
 r#"{"data":{"info":{},"messages":[{"files":[{"data":"bytes"}],"type":"user","text":"old","text":"last"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":"[1,2]"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":"not json"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":null},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::RawValue":"[1]","extra":1},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"first":0,"$serde_json::private::RawValue":"not json"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"$serde_json::private::RawValue":"{\"type\":\"user\",\"text\":\"raw\"}"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"$serde_json::private::RawValue":"{\"type\":\"user\"}","extra":0}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::Number":"not a number"},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","files":{"$serde_json::private::Number":1e999},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":1e999,"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":"\ud800","text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":{"a":1,"a":1e999},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":[1,],"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"assistant","type":"user","text":"a","content":[]}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","text":"a","type":"assistant","content":[{"type":"text","text":"b"}]}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"user","other":{"a":1,1:2},"text":"a"}]}}"#,
 r#"{"data":{"info":{},"messages":[[],null,1,{"type":"shell","output":{"output":"a"},"command":"b"}]}}"#,
 r#"{"data":{"info":{},"messages":[{"type":"assistant","content":[]}]}} trailing ignored"#,
 r#"{"data":{"info":{},"messages":{"$serde_json::private::RawValue":"[{\"type\":\"user\",\"text\":\"a\"}]"}}}"#,
 r#"{"data":{"info":{},"messages":[]}, "unknown":{"$serde_json::private::RawValue":"not json"}}"#,
 ]{check(raw.as_bytes());}
 for depth in 115..=140 {
  for object in [false,true]{
   let nested=if object {"{\"x\":".repeat(depth)+"0"+&"}".repeat(depth)}else{"[".repeat(depth)+"0"+&"]".repeat(depth)};
   for key in ["ignored","files","type"]{
    let raw=format!(r#"{{"data":{{"info":{{}},"messages":[{{"{key}":{nested},"type":"user","text":"a"}}]}}}}"#);
    check(raw.as_bytes());
   }
   let raw=format!(r#"{{"data":{{"info":{{}},"messages":[]}},"ignored":{nested}}}"#); check(raw.as_bytes());
  }
 }
 check(b"{\"data\":{\"info\":{},\"messages\":[{\"type\":\"user\",\"files\":[\"\xff\"],\"text\":\"a\"}]}}");
 let vals=[json!(null),json!(true),json!(12),json!("x🧭"),json!({}),json!([]),json!({"nested":{"arr":[0,false,"ü"]}})];
 let mut count=0;
 for a in &vals{for b in &vals{for c in &vals{
  let raw=json!({"data":{"info":{},"messages":[
  {"type":"user","text":a,"files":[b,c],"metadata":c,"content":null},
  {"type":"shell","command":a,"output":{"output":b,"other":c},"files":c},
  {"type":"assistant","content":[a,{"type":"text","text":b,"meta":c},{"type":"reasoning","text":a},{"type":"tool","name":c,"state":{"status":"error","input":c,"error":{"message":a},"content":[b]}}],"metadata":b},
  {"type":"assistant","content":[{"type":"future_type","state":{"status":"running","input":a,"content":[b]}},{"type":"tool","name":c,"state":{"status":"completed","input":b,"content":[{"type":"text","text":a,"uri":c},{"type":"file","name":b,"uri":a},c]}}],"files":a},
  {"type":a,"text":b,"content":c,"attachments":c}
 ]},"omitted":c}).to_string();check(raw.as_bytes());count+=1;
 }}}
 println!("{} generated + 21 malformed/raw/duplicate + depth corpus, each four flags and repair/no repair",count)
}
fn stat()->u64{std::fs::read_to_string("/proc/self/status").unwrap().lines().find_map(|l|l.strip_prefix("VmHWM:")).unwrap().split_whitespace().next().unwrap().parse().unwrap()}
fn ticks()->u64{let stat=std::fs::read_to_string("/proc/thread-self/stat").unwrap();stat[stat.rfind(')').unwrap()+2..].split_whitespace().skip(11).take(2).map(|t|t.parse::<u64>().unwrap()).sum()}
fn main(){
 let a:Vec<_>=std::env::args().collect();if a.len()==1{check_all();return}
 let mode=&a[1];let input=std::fs::read(&a[2]).unwrap();let reps:usize=a[3].parse().unwrap();
 let starting=stat();let cpu=ticks();let t=std::time::Instant::now();let mut parse=0;let mut sum=0;
 for _ in 0..reps{
  let p=std::time::Instant::now();let v=if mode=="old"{old::<false,false>(&input,true)}else{new::<false,false>(&input,true)}.unwrap();parse+=p.elapsed().as_nanos();
  let text=written(|out|markdown(v,false,false,out)).unwrap();sum+=std::hint::black_box(text.len());
 }
 println!("{mode} {} {reps} parse_ns={:.0} total_ns={:.0} ticks={} start_hwm={starting} peak={} checksum={sum}",a[2],parse as f64/reps as f64,t.elapsed().as_nanos() as f64/reps as f64,ticks()-cpu,stat());
}
