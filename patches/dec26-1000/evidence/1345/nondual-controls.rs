use std::{process::ExitStatus,os::unix::process::ExitStatusExt};use serde_json::{Value,json};
use serde_core::{Serialize,Serializer,ser::SerializeMap};
const TIMEOUT_MS:u64=60_000;const MAX_MAX_BYTES:usize=200*1024;
#[derive(Clone,Copy)]enum GitCommand{Status,Diff}
struct ToolCallDto{id:String,name:String,args:Value}
struct BoundedBuffer{bytes:Vec<u8>,original_len:usize,truncated:bool}
struct GitOutput{status:ExitStatus,stdout:BoundedBuffer,stderr:BoundedBuffer}

mod old{use super::*;
pub(super) fn finish_git_result(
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


}
fn finish_git_result(
    call: &ToolCallDto,
    command_kind: GitCommand,
    output: GitOutput,
    timed_out: bool,
    max_bytes: usize,
) -> String {
    let ok = output.status.success() && !timed_out;
    let (mut rendered, split) = if !output.stdout.bytes.is_empty() && !output.stderr.bytes.is_empty() {
        (
            String::new(),
            Some((output.stdout.bytes, output.stderr.bytes)),
        )
    } else {
        (
            render_single_git_output(output.stdout.bytes, output.stderr.bytes),
            None,
        )
    };
    if split.is_none() && rendered.is_empty() && ok {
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

    if let Some((stdout, stderr)) = split {
        return encode_split_git_result(&call.id, &call.name, ok, stdout, stderr, error, metadata);
    }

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

fn render_single_git_output(stdout: Vec<u8>, stderr: Vec<u8>) -> String {
    debug_assert!(stdout.is_empty() || stderr.is_empty());
    if stdout.is_empty() {
        owned_lossy_output(stderr)
    } else {
        owned_lossy_output(stdout)
    }
}

struct JoinedGitOutput<'a> {
    stdout: &'a str,
    stderr: &'a str,
}

impl std::fmt::Display for JoinedGitOutput<'_> {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(self.stdout)?;
        formatter.write_str("\n")?;
        formatter.write_str(self.stderr)
    }
}

impl Serialize for JoinedGitOutput<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.collect_str(self)
    }
}

// Stream the two captured channels into one JSON string. Keep the existing
// result's actual map order (including serde_json's preserve_order feature)
// instead of materializing another full joined output String.
struct SplitGitReply<'a> {
    shell: &'a serde_json::Map<String, Value>,
    output: JoinedGitOutput<'a>,
}

impl Serialize for SplitGitReply<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut map = serializer.serialize_map(Some(self.shell.len()))?;
        for (key, value) in self.shell {
            if key == "output" {
                map.serialize_entry(key, &self.output)?;
            } else {
                map.serialize_entry(key, value)?;
            }
        }
        map.end()
    }
}

fn encode_split_git_result(
    call_id: &str,
    name: &str,
    ok: bool,
    stdout: Vec<u8>,
    stderr: Vec<u8>,
    error: Option<String>,
    metadata: Value,
) -> String {
    let stdout = owned_lossy_output(stdout);
    let diagnostic = String::from_utf8_lossy(&stderr);
    let shell = tool_result(call_id, name, ok, String::new(), error, metadata);
    let reply = SplitGitReply {
        shell: shell.as_object().expect("Git result object"),
        output: JoinedGitOutput {
            stdout: &stdout,
            stderr: &diagnostic,
        },
    };
    // As for the single-channel writer, ordinary line-oriented output
    // usually needs only modest escape headroom. Stock serde handles more.
    let width = stdout.len() + diagnostic.len() + 1;
    let mut wire = Vec::with_capacity(width + width / 16 + 512);
    serde_json::to_writer(&mut wire, &reply).expect("writing Git result JSON to a Vec");
    drop(stdout);
    drop(diagnostic);
    drop(stderr);
    wire.shrink_to_fit();
    String::from_utf8(wire).expect("Git result JSON is UTF-8")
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


#[test]
fn captured_git_output_keeps_lossy_decoding_and_channel_separator() {
    for (stdout, stderr, expected) in [
        (&b""[..], &b""[..], ""),
        (&b"out\n"[..], &b"err\n"[..], "out\n\nerr\n"),
        (&b""[..], &b"err\xff\n"[..], "err�\n"),
        (&b"out\xf0\x9f"[..], &b""[..], "out�"),
        (&b"out\xff"[..], &b"err\xff"[..], "out�\nerr�"),
        (&b"out\xf0\x9f"[..], &b"\x92\xa9err"[..], "out�\n��err"),
    ] {
        if stdout.is_empty() || stderr.is_empty() {
            assert_eq!(
                render_single_git_output(stdout.to_vec(), stderr.to_vec()),
                expected
            );
        } else {
            let wire = encode_split_git_result(
                "id",
                "git_diff",
                true,
                stdout.to_vec(),
                stderr.to_vec(),
                None,
                json!({}),
            );
            let reply: Value = serde_json::from_str(&wire).unwrap();
            assert_eq!(reply["output"], expected);
        }
    }
}
#[test]
fn git_render_moves_stderr_only_output_and_sizes_split_reply_once() {
    let diagnostic = "подробности ⚙\n".repeat(8_000).into_bytes();
    let bytes = diagnostic.len();
    let ptr = diagnostic.as_ptr();
    let only_error = render_single_git_output(Vec::new(), diagnostic);
    println!(
        "stderr-only output buffer reused: {}",
        std::ptr::eq(only_error.as_ptr(), ptr)
    );
    assert_eq!(only_error.len(), bytes);
    assert!(only_error.starts_with("подробности ⚙"));

    let raw = vec![b'x'; 88_000];
    let warning = b"warning: ordinary line ending";
    let mixed = encode_split_git_result(
        "id",
        "git_diff",
        true,
        raw,
        warning.to_vec(),
        None,
        json!({}),
    );
    let reply: Value = serde_json::from_str(&mixed).unwrap();
    let text = reply["output"].as_str().unwrap();
    assert_eq!(text.len(), 88_000 + 1 + warning.len());
    assert!(text.ends_with("\nwarning: ordinary line ending"));
    println!("split reply capacity: {}", mixed.capacity());
    assert!(std::ptr::eq(only_error.as_ptr(), ptr));
    assert_eq!(mixed.capacity(), mixed.len());
}
#[test]
fn large_incomplete_utf8_suffix_reuses_owned_capture_and_keeps_lossy_results() {
    let prefix = "абвг🧩 ".repeat(9_000).into_bytes();
    for unit in ["я", "€", "🙂"] {
        for len in 1..unit.len() {
            let mut bytes = Vec::with_capacity(prefix.len() + 3);
            bytes.extend_from_slice(&prefix);
            bytes.extend_from_slice(&unit.as_bytes()[..len]);
            let expected = String::from_utf8_lossy(&bytes).into_owned();
            let allocation = bytes.as_ptr();
            let result = owned_lossy_output(bytes);
            assert_eq!(result, expected);
            // There is no shrink for an exact fit, so the three-byte
            // unfinished scalar also proves the output retains its owner.
            if len == 3 {
                assert_eq!(result.as_ptr(), allocation);
            }
            assert_eq!(result.capacity(), result.len());
        }
    }
    let mut padded = Vec::with_capacity(prefix.len() * 2);
    padded.extend_from_slice(&prefix);
    padded.extend_from_slice(&"🫐".as_bytes()[..3]);
    let expected = String::from_utf8_lossy(&padded).into_owned();
    let result = owned_lossy_output(padded);
    assert_eq!(result, expected);
    assert_eq!(result.capacity(), result.len());
    for malformed in [
        &b"\xf0\xe2\x82"[..],
        &b"\xff\xf0\x9f"[..],
        &b"\x80\x80\xc3"[..],
        &b"\x80\x80\xc0"[..],
        &b"\xed\xa0\x80"[..],
        &b"\xf0\x9f\x92"[..],
        &b"\x80z\xf0"[..],
    ] {
        let mut bytes = prefix.clone();
        bytes.extend_from_slice(malformed);
        let reference = String::from_utf8_lossy(&bytes).into_owned();
        assert_eq!(owned_lossy_output(bytes), reference);
    }
}
#[test]
fn large_git_reply_keeps_the_exact_compact_tool_result() {
    use std::os::unix::process::ExitStatusExt;

    let ascii = "+line with \"quote\" and one \\ slash\t\n".repeat(1300);
    let controls: String = (0..32).map(char::from).cycle().take(34_001).collect();
    let mixed = format!("{ascii}привет🦀\n");
    for (text, stderr, timed_out) in [
        ("x".repeat(48 * 1024 - 1), "", false),
        ("x".repeat(48 * 1024), "", false),
        ("x\n".repeat(24 * 1024), "", false),
        ("x\n".repeat(48 * 1024), "", false),
        ("x".repeat(96 * 1024 + 1), "", false),
        (ascii, "some diagnostic\n", true),
        (controls, "", false),
        (mixed, "текст\n", false),
    ] {
        let stdout_bytes = text.len();
        let stderr_bytes = stderr.len();
        let output = GitOutput {
            status: ExitStatus::from_raw(0),
            stdout: BoundedBuffer {
                bytes: text.as_bytes().to_vec(),
                original_len: stdout_bytes,
                truncated: false,
            },
            stderr: BoundedBuffer {
                bytes: stderr.as_bytes().to_vec(),
                original_len: stderr_bytes,
                truncated: false,
            },
        };
        let call = ToolCallDto {
            id: "quote-\"-я".into(),
            name: "git_diff".into(),
            args: Value::Null,
        };
        let wire = finish_git_result(&call, GitCommand::Diff, output, timed_out, MAX_MAX_BYTES);
        let expected_output = if stderr.is_empty() {
            text
        } else {
            format!("{text}\n{stderr}")
        };
        let expected = tool_result(
            &call.id,
            &call.name,
            !timed_out,
            expected_output,
            timed_out.then(|| format!("git command timed out after {TIMEOUT_MS}ms")),
            json!({
                "status": 0,
                "stdout_bytes": stdout_bytes,
                "stderr_bytes": stderr_bytes,
                "stdout_truncated": false,
                "stderr_truncated": false,
                "timed_out": timed_out,
                "timeout_ms": TIMEOUT_MS,
                "max_bytes": MAX_MAX_BYTES,
            }),
        )
        .to_string();
        assert_eq!(wire, expected);
    }
}
#[test]
fn exact_split_matches_original_wire_for_malformed_and_truncated_channels() {
 let call=ToolCallDto{id:r#"escaped "id""#.into(),name:"git_diff".into(),args:Value::Null};
 let samples=[&b""[..],b"abc\n",b"abc\xff",b"\xf0\x9f",b"\x92\xa9",b"\xed\xa0\x80",b"\0\t\"\\",b"\r\n"];
 let mut cases=0;
 for a in samples{for b in samples{for n in [1,2,31,10000]{for code in [0,1,7]{for timedout in [false,true]{
  let make=||{let aa=a.repeat(n);let bb=b.repeat(n);let len_a=aa.len();let len_b=bb.len();GitOutput{status:ExitStatus::from_raw(code<<8),stdout:BoundedBuffer{bytes:aa.into_iter().take(MAX_MAX_BYTES).collect(),original_len:len_a,truncated:len_a>MAX_MAX_BYTES},stderr:BoundedBuffer{bytes:bb.into_iter().take(MAX_MAX_BYTES).collect(),original_len:len_b,truncated:len_b>MAX_MAX_BYTES}}};
  assert_eq!(old::finish_git_result(&call,GitCommand::Diff,make(),timedout,MAX_MAX_BYTES),finish_git_result(&call,GitCommand::Diff,make(),timedout,MAX_MAX_BYTES));
  cases+=1;
 }}}}}
 println!("parity={cases}");
}

#[test]
fn split_git_wire_keeps_independent_lossy_cut_boundaries_and_lengths() {
    use std::os::unix::process::ExitStatusExt;

    let call = ToolCallDto {
        id: "id".into(),
        name: "git_diff".into(),
        args: Value::Null,
    };
    let wire = finish_git_result(
        &call,
        GitCommand::Diff,
        GitOutput {
            status: ExitStatus::from_raw(7 << 8),
            stdout: BoundedBuffer {
                bytes: b"out\xf0\x9f".to_vec(),
                original_len: 100,
                truncated: true,
            },
            stderr: BoundedBuffer {
                bytes: b"\x92\xa9err".to_vec(),
                original_len: 200,
                truncated: true,
            },
        },
        false,
        5,
    );
    let expected = tool_result(
        &call.id,
        &call.name,
        false,
        "out�\n��err".into(),
        Some("git exited with code 7".into()),
        json!({
            "status": 7,
            "stdout_bytes": 100,
            "stderr_bytes": 200,
            "stdout_truncated": true,
            "stderr_truncated": true,
            "timed_out": false,
            "timeout_ms": TIMEOUT_MS,
            "max_bytes": 5,
        }),
    )
    .to_string();
    assert_eq!(wire, expected);
    assert_eq!(wire.capacity(), wire.len());
}

use std::{fs,hint::black_box};
fn cpu_ticks()->u64{let s=fs::read_to_string("/proc/self/stat").unwrap();let p=s.rsplit_once(") ").unwrap().1.split_whitespace().collect::<Vec<_>>();p[11].parse::<u64>().unwrap()+p[12].parse::<u64>().unwrap()}
fn main(){
 let args:Vec<_>=std::env::args().collect();let m=&args[1];let n:usize=args[2].parse().unwrap();
 let limit=if m=="real64"{65536}else{204800};
 let (stdout,stderr)=match m.as_str(){
 "real64"|"real200"=>(fs::read("/tmp/modules-git-split/fixture/stdout.bin").unwrap(),fs::read("/tmp/modules-git-split/fixture/stderr.bin").unwrap()),
 "stdoutonly"=>(fs::read("/tmp/modules-git-split/fixture/stdout.bin").unwrap(),Vec::new()),
 "stderronly"=>(Vec::new(),fs::read("/tmp/modules-git-split/fixture/stderr.bin").unwrap()),
 "small"=>(b" M src/main.rs\n".repeat(5),Vec::new()),
 "small_dual"=>(b" M src/main.rs\n".repeat(5),b"warning\n".repeat(2)),
 "mixed_dual"=>("строка с кодом 🦀\n".repeat(6000).into_bytes(),b"warning: check source\n".repeat(7000)),
 "dual"=>(b"a line with ordinary ascii text\n".repeat(6400),b"warning: check source\n".repeat(7000)),
 _=>panic!()
 };
 let call=ToolCallDto{id:"id".into(),name:"git_diff".into(),args:Value::Null};
 let make=||{GitOutput{status:ExitStatus::from_raw(0),stdout:BoundedBuffer{bytes:stdout[..stdout.len().min(limit)].to_vec(),original_len:stdout.len(),truncated:stdout.len()>limit},stderr:BoundedBuffer{bytes:stderr[..stderr.len().min(limit)].to_vec(),original_len:stderr.len(),truncated:stderr.len()>limit}}};
 let old=||old::finish_git_result(&call,GitCommand::Diff,make(),false,limit);
 let new=||finish_git_result(&call,GitCommand::Diff,make(),false,limit);
 if let Some(v)=args.get(3){
  let out=if v=="old"{old()}else{new()};let m=fs::read_to_string("/proc/self/status").unwrap();let p=fs::read_to_string("/proc/self/smaps_rollup").unwrap();
  println!("{} {} len={} cap={} {} {}",args[1],v,out.len(),out.capacity(),m.lines().find(|x|x.starts_with("VmHWM:")).unwrap(),p.lines().find(|x|x.starts_with("Pss_Anon:")).unwrap());black_box(out);return;
 }
 assert_eq!(old(),new());for _ in 0..5{black_box(old());black_box(new());}
 let orders=[[0,1,2],[2,0,1],[1,2,0],[2,1,0],[0,2,1],[1,0,2],[2,0,1]];
 let mut all=[Vec::new(),Vec::new(),Vec::new()];
 for (i,order) in orders.into_iter().enumerate(){
 let mut v=[0.0;3];for a in order{let before=cpu_ticks();for _ in 0..n{black_box(if a==2{new()}else{old()});}let elapsed=cpu_ticks()-before;v[a]=elapsed as f64*10000./n as f64;all[a].push(v[a]);}
 println!("{m} {i} {:?}",v);
 }
 for a in 0..3{all[a].sort_by(f64::total_cmp)}
 println!("{m} median {:?}", [all[0][3],all[1][3],all[2][3]]);
}
