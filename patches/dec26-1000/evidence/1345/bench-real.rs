use std::{process::ExitStatus,os::unix::process::ExitStatusExt,time::Instant,hint::black_box};use serde_json::{Value,json};
const TIMEOUT_MS:u64=60_000;
#[derive(Clone,Copy)]enum GitCommand{Status,Diff}
struct ToolCallDto{id:String,name:String,args:Value}
struct BoundedBuffer{bytes:Vec<u8>,original_len:usize,truncated:bool}
struct GitOutput{status:ExitStatus,stdout:BoundedBuffer,stderr:BoundedBuffer}
fn finish_git_result(
    call: &ToolCallDto,
    command_kind: GitCommand,
    output: GitOutput,
    timed_out: bool,
    max_bytes: usize,
) -> String {
    let ok = output.status.success() && !timed_out;
    let mut rendered = render_git_output(output.stdout.bytes, output.stderr.bytes);
    if rendered.is_empty() && ok {
        rendered = match command_kind {
            GitCommand::Status => "(clean working tree)".to_owned(),
            GitCommand::Diff => "(no diff)".to_owned(),
        };
    }

    let status = output.status.code();
    let error = if timed_out {
        Some(format!("git command timed out after {TIMEOUT_MS}ms"))
    } else if ok {
        None
    } else {
        Some(match status {
            Some(code) => format!("git exited with code {code}"),
            None => "git terminated by signal".to_owned(),
        })
    };
    let metadata = json!({
        "status": status,
        "stdout_bytes": output.stdout.original_len,
        "stderr_bytes": output.stderr.original_len,
        "stdout_truncated": output.stdout.truncated,
        "stderr_truncated": output.stderr.truncated,
        "timed_out": timed_out,
        "timeout_ms": TIMEOUT_MS,
        "max_bytes": max_bytes,
    });

    let width = rendered.len();
    // Keep the shortcut around the usual 64 KiB line-oriented capture.
    // The formatter is already efficient for long literal spans, or
    // when a separate whole-wire UTF-8 check costs more than it saves.
    // Check the tail first, where a byte cut may have left a replacement.
    if !(48 * 1024..=96 * 1024).contains(&width)
        || !rendered.as_bytes()[..512].contains(&b'\n')
        || !rendered.as_bytes()[width - 64..].is_ascii()
        || !rendered.is_ascii()
    {
        return tool_result(&call.id, &call.name, ok, rendered, error, metadata).to_string();
    }
    let reply = tool_result(&call.id, &call.name, ok, rendered, error, metadata);
    // Most diff lines only add one escaped LF. Avoid the formatter's
    // growing buffer without a second escape scan; the standard writer
    // still handles denser escapes and arbitrarily sized metadata.
    let mut wire = Vec::with_capacity(width + width / 16 + 512);
    serde_json::to_writer(&mut wire, &reply).expect("writing Git result JSON to a Vec");
    drop(reply);
    wire.shrink_to_fit();
    String::from_utf8(wire).expect("Git result JSON is UTF-8")
}

fn owned_lossy_output(bytes: Vec<u8>) -> String {
    match String::from_utf8(bytes) {
        Ok(text) => text,
        Err(error) => {
            let invalid = error.utf8_error();
            let mut bytes = error.into_bytes();
            if bytes.len() >= 8 * 1024 && invalid.error_len().is_none() {
                // A large byte-bounded diff often stops inside one scalar.
                // The entire prefix is already known to be valid: replace
                // only the unfinished tail in the owned capture rather than
                // allocating a second lossy copy of all the text.
                const REPLACEMENT: &[u8] = "�".as_bytes();
                bytes.truncate(invalid.valid_up_to());
                bytes.reserve_exact(REPLACEMENT.len());
                bytes.extend_from_slice(REPLACEMENT);
                let mut text = String::from_utf8(bytes)
                    .expect("valid UTF-8 prefix followed by a replacement character");
                // As in the lossy path, don't pin pipe growth slack.
                text.shrink_to_fit();
                return text;
            }
            String::from_utf8_lossy(&bytes).into_owned()
        }
    }
}

fn render_git_output(stdout: Vec<u8>, stderr: Vec<u8>) -> String {
    // A failed command often has only diagnostics. The captured input
    // already owns those bytes; move its allocation into the reply.
    if stdout.is_empty() {
        return owned_lossy_output(stderr);
    }
    let mut rendered = owned_lossy_output(stdout);
    if !stderr.is_empty() {
        let diagnostic = String::from_utf8_lossy(&stderr);
        // Reserve before the newline rather than doubling a full stdout
        // buffer for one separator and a short diagnostic.
        rendered.reserve_exact(1 + diagnostic.len());
        rendered.push('\n');
        rendered.push_str(&diagnostic);
    }
    rendered
}

fn tool_result(
    call_id: &str,
    tool_name: &str,
    ok: bool,
    output: String,
    error: Option<String>,
    metadata: Value,
) -> Value {
    let mut metadata = metadata;
    if let Some(object) = metadata.as_object_mut() {
        object.insert("tool".to_owned(), json!(tool_name));
    }
    // Передаём владение готовой строкой вместо её копирования через json!.
    Value::Object(
        [
            ("call_id", Value::String(call_id.to_owned())),
            ("ok", Value::Bool(ok)),
            ("output", Value::String(output)),
            ("content", Value::Array(Vec::new())),
            ("error", error.map_or(Value::Null, Value::String)),
            ("metadata", metadata),
        ]
        .into_iter()
        .map(|(name, value)| (name.to_owned(), value))
        .collect(),
    )
}

fn finish_git_direct(
    call: &ToolCallDto,
    command_kind: GitCommand,
    output: GitOutput,
    timed_out: bool,
    max_bytes: usize,
) -> String {
    let ok = output.status.success() && !timed_out;
    let mut rendered = render_git_output(output.stdout.bytes, output.stderr.bytes);
    if rendered.is_empty() && ok {
        rendered = match command_kind {
            GitCommand::Status => "(clean working tree)".to_owned(),
            GitCommand::Diff => "(no diff)".to_owned(),
        };
    }

    let status = output.status.code();
    let error = if timed_out {
        Some(format!("git command timed out after {TIMEOUT_MS}ms"))
    } else if ok {
        None
    } else {
        Some(match status {
            Some(code) => format!("git exited with code {code}"),
            None => "git terminated by signal".to_owned(),
        })
    };
    let metadata = json!({
        "status": status,
        "stdout_bytes": output.stdout.original_len,
        "stderr_bytes": output.stderr.original_len,
        "stdout_truncated": output.stdout.truncated,
        "stderr_truncated": output.stderr.truncated,
        "timed_out": timed_out,
        "timeout_ms": TIMEOUT_MS,
        "max_bytes": max_bytes,
    });

    let reply = tool_result(&call.id, &call.name, ok, rendered, error, metadata);
    serde_json::to_string(&reply).expect("git result is serializable")
}
fn finish_git_reserved(
    call: &ToolCallDto,
    command_kind: GitCommand,
    output: GitOutput,
    timed_out: bool,
    max_bytes: usize,
) -> String {
    let ok = output.status.success() && !timed_out;
    let mut rendered = render_git_output(output.stdout.bytes, output.stderr.bytes);
    if rendered.is_empty() && ok {
        rendered = match command_kind {
            GitCommand::Status => "(clean working tree)".to_owned(),
            GitCommand::Diff => "(no diff)".to_owned(),
        };
    }

    let status = output.status.code();
    let error = if timed_out {
        Some(format!("git command timed out after {TIMEOUT_MS}ms"))
    } else if ok {
        None
    } else {
        Some(match status {
            Some(code) => format!("git exited with code {code}"),
            None => "git terminated by signal".to_owned(),
        })
    };
    let metadata = json!({
        "status": status,
        "stdout_bytes": output.stdout.original_len,
        "stderr_bytes": output.stderr.original_len,
        "stdout_truncated": output.stdout.truncated,
        "stderr_truncated": output.stderr.truncated,
        "timed_out": timed_out,
        "timeout_ms": TIMEOUT_MS,
        "max_bytes": max_bytes,
    });

    let width = rendered.len();
    let reply = tool_result(&call.id, &call.name, ok, rendered, error, metadata);
    let mut wire=Vec::with_capacity(width+width/16+512);
    serde_json::to_writer(&mut wire,&reply).expect("writing JSON");
    drop(reply);
    wire.shrink_to_fit();
    String::from_utf8(wire).expect("JSON UTF8")
}

fn finish_git_split(
    call: &ToolCallDto,
    command_kind: GitCommand,
    output: GitOutput,
    timed_out: bool,
    max_bytes: usize,
) -> String {
    if output.stdout.bytes.is_empty() || output.stderr.bytes.is_empty() {
        return finish_git_result(call, command_kind, output, timed_out, max_bytes);
    }
    let ok = output.status.success() && !timed_out;
    let stdout = owned_lossy_output(output.stdout.bytes);
    let stderr = String::from_utf8_lossy(&output.stderr.bytes);

    let status = output.status.code();
    let error = if timed_out {
        Some(format!("git command timed out after {TIMEOUT_MS}ms"))
    } else if ok {
        None
    } else {
        Some(match status {
            Some(code) => format!("git exited with code {code}"),
            None => "git terminated by signal".to_owned(),
        })
    };
    let metadata = json!({
        "status": status,
        "stdout_bytes": output.stdout.original_len,
        "stderr_bytes": output.stderr.original_len,
        "stdout_truncated": output.stdout.truncated,
        "stderr_truncated": output.stderr.truncated,
        "timed_out": timed_out,
        "timeout_ms": TIMEOUT_MS,
        "max_bytes": max_bytes,
    });

    let shell = tool_result(&call.id, &call.name, ok, String::new(), error, metadata);
    let reply = SplitReply { shell: shell.as_object().expect("tool result"), stdout: &stdout, stderr: &stderr };
    serde_json::to_string(&reply).expect("standard JSON result")
}

struct JoinedOutput<'a>{stdout:&'a str,stderr:&'a str}
impl std::fmt::Display for JoinedOutput<'_>{
 fn fmt(&self,f:&mut std::fmt::Formatter<'_>)->std::fmt::Result{
  use std::fmt::Write as _;
  f.write_str(self.stdout)?;
  f.write_char('\n')?;
  f.write_str(self.stderr)
 }
}
impl serde_core::Serialize for JoinedOutput<'_>{
 fn serialize<S:serde_core::Serializer>(&self,s:S)->Result<S::Ok,S::Error>{s.collect_str(self)}
}
struct SplitReply<'a>{shell:&'a serde_json::Map<String,Value>,stdout:&'a str,stderr:&'a str}
impl serde_core::Serialize for SplitReply<'_>{
 fn serialize<S:serde_core::Serializer>(&self,s:S)->Result<S::Ok,S::Error>{
  use serde_core::ser::SerializeMap;
  let mut map=s.serialize_map(Some(self.shell.len()))?;
  for (key,value) in self.shell {
   if key=="output"{map.serialize_entry(key,&JoinedOutput{stdout:self.stdout,stderr:self.stderr})?;}
   else{map.serialize_entry(key,value)?;}
  }
  map.end()
 }
}
fn main(){
 let args:Vec<_>=std::env::args().collect();
 let call=ToolCallDto{id:"quote-\"-я".into(),name:"git_diff".into(),args:Value::Null};
 let make=|s:&str,e:&str,code:bool,limit:usize| GitOutput{status:ExitStatus::from_raw(if code{7<<8}else{0}),stdout:BoundedBuffer{bytes:s.as_bytes()[..s.len().min(limit)].to_vec(),original_len:s.len(),truncated:s.len()>limit},stderr:BoundedBuffer{bytes:e.as_bytes()[..e.len().min(limit)].to_vec(),original_len:e.len(),truncated:e.len()>limit}};
 if args[1]=="test" {let mut count=0;
 for len in [0,1,32,127,128,1024,49151,49152,49153,65536,98304,98305,204800]{
 for unit in ["x","x\n","Я","🦀","abc \"xyz\r\n","\0\t"]{
 for err in ["","diag\n","ошибка🦀"]{
 for timed_out in [false,true]{
 let s=unit.repeat(len/unit.len());
 let a=finish_git_result(&call,GitCommand::Diff,make(&s,err,timed_out,204800),timed_out,204800);
 assert_eq!(a,finish_git_split(&call,GitCommand::Diff,make(&s,err,timed_out,204800),timed_out,204800));
 assert_eq!(a,finish_git_reserved(&call,GitCommand::Diff,make(&s,err,timed_out,204800),timed_out,204800));count+=1;
 }}}}
 println!("parity={count}");return;
 }
 let m=&args[1];let variant=&args[2];let n:usize=args[3].parse().unwrap();
 let limit=if m=="real64"{65536}else{204800};
 let (s,e)=match m.as_str(){
 "real64"|"real200"=>(std::fs::read_to_string("/tmp/modules-git-split/fixture/stdout.bin").unwrap(),std::fs::read_to_string("/tmp/modules-git-split/fixture/stderr.bin").unwrap()),
 "small"=>(" M src/main.rs\n?? untracked\n".repeat(5),String::new()),
 "line64"=>("a line with ordinary ascii text\n".repeat(2048),String::new()),
 "line200"=>("a line with ordinary ascii text\n".repeat(6400),String::new()),
 "literal"=>("x".repeat(204800),String::new()),
 "unicode"=>("строка с кодом 🦀\n".repeat(6000),String::new()),
 "escape"=>("\0\t\r\n\"\\".repeat(29000),String::new()),
 "small_dual"=>(" M src/main.rs\n".repeat(5),"warning\n".repeat(2)),
 "mixed_dual"=>("строка с кодом 🦀\n".repeat(6000),"warning: check source\n".repeat(7000)),
 "dual"=>("a line with ordinary ascii text\n".repeat(6400),"warning: check source\n".repeat(7000)),
 _=>panic!()
 };
 let go=||match variant.as_str(){
 "old"=>finish_git_result(&call,GitCommand::Diff,make(&s,&e,false,limit),false,limit),
 "split"=>finish_git_split(&call,GitCommand::Diff,make(&s,&e,false,limit),false,limit),
 "direct"=>finish_git_direct(&call,GitCommand::Diff,make(&s,&e,false,limit),false,limit),
 "reserve"=>finish_git_reserved(&call,GitCommand::Diff,make(&s,&e,false,limit),false,limit),_=>panic!()};
 if args.get(4).is_some_and(|x|x=="memory"){
 let out=go();let m=std::fs::read_to_string("/proc/self/status").unwrap();let p=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
 println!("{} {} len={} cap={} {} {}",args[1],variant,out.len(),out.capacity(),m.lines().find(|x|x.starts_with("VmHWM:")).unwrap(),p.lines().find(|x|x.starts_with("Pss_Anon:")).unwrap());black_box(out);return;
 }
 assert_eq!(finish_git_result(&call,GitCommand::Diff,make(&s,&e,false,limit),false,limit),finish_git_split(&call,GitCommand::Diff,make(&s,&e,false,limit),false,limit));
 for _ in 0..10{black_box(go());}
 let ticks=||{let s=std::fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()};let before=ticks();let t=Instant::now();for _ in 0..n{black_box(go());}let used=ticks()-before;
 println!("{m} {variant} {:.3} {:.3}",t.elapsed().as_nanos() as f64/n as f64/1000.0,used as f64*10000.0/n as f64);
}
