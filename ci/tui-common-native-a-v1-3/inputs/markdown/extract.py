"""Exact source-linked Markdown export phase; no compiler."""
from pathlib import Path
import hashlib
F=Path(__file__).resolve().parent
P=F.parent
def checked(path,blob):
    b=path.read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest()==blob,path
    return b.decode()
def section(s,a,b):
    i=s.index(a)
    assert s.count(a)==1,a
    return s[i:s.index(b,i)]
def write(name,content):
    path=F/name
    if path.exists():
        assert path.read_bytes()==content.encode(),name
    else:
        with path.open('x')as f:f.write(content)
API='packages/cli-rs/crates/api/src/client.rs'
ACTIONS='packages/cli-rs/crates/tui/src/routes/session/actions.rs'
MODULE='packages/cli-rs/crates/tui/src/routes/session/actions/markdown_export.rs'
before_api=checked(P/'before'/API,'ca97e610f04aefe01402e33cfed5e46772fa987b')
after_api=checked(P/'after'/API,'ecacf8193ac2df8ba5854eded6a31f10c73c3044')
before=checked(P/'before'/ACTIONS,'8788b97eaf0b0f54886395e369b015089cd9eeef')
after=checked(P/'after'/ACTIONS,'be68faf8a24f75efe7e09489d71c552c48d21ec0')
module=checked(P/'after'/MODULE,'db1202c25a7cffca66584f944ad5750370033355')
title=checked(P/'source-proof/session_list.rs','8a50e69da04f13e48bcea8a5497134cfa3192713')
write('session_list.rs','//! Exact title reader used by the Markdown export.\nuse opencode_api::generated::SessionInfo;\nuse opencode_util::time;\n'+section(title,'pub fn title(session: &SessionInfo)','pub fn project_name('))
write('markdown_export.rs',module)
# The actual Value decode body, specialized to Value as transcript() does.
old_decode=section(before_api,'        // Reads the value only, so bytes after it are not checked.', '\n    }')
assert old_decode.count('T::deserialize')==1
old_decode=old_decode.replace('T::deserialize','Value::deserialize')
# Source inline envelope extraction; only lift it out of its async closure.
old_data=section(before,'        // Keep the transfer payload as sent, but don\'t report success for a missing or malformed envelope.', '\n    }\n}')
old_data='\n'.join(line[4:] for line in old_data.splitlines())
new_data=section(after,'fn transcript_data(mut body: Value)', '/// What an export made')
assert old_data in new_data
helper=section(after_api,'// Reads the value only, so bytes after it are not checked.', '/// `serde_json::from_slice`')
project_code=section(after_api,'        decode_json(&bytes, |bytes| {','\n    }')
ordinary_code=section(after_api,'        decode_json(&bytes, |bytes| T::deserialize','\n    }')
assert ordinary_code.count('T::deserialize')==1
ordinary_code=ordinary_code.replace('T::deserialize','Value::deserialize')
common_header='''//! Exact pinned TUI Value decoder, envelope extraction and Markdown writer.
use serde::Deserialize;
use serde_json::Value;
use std::io::Write;
use opencode_api::{error::Error, generated::SessionInfo};
use opencode_api_types::de::well_formed;
'''
def writer(s):
    return section(s,'fn written(write:', '/// Writes fields directly')+section(s,'fn markdown(mut transcript:', '\n#[cfg(test)]')+'\n'+section(s,'fn text_value(value:', 'fn toast(tui:')
# Same read dispatch, minus transport and executor. New branch once for a
# Markdown request that excludes at least one kind of content.
assert 'TranscriptRead::Markdown { thinking, tools } if !thinking || !tools =>' in after
assert 'client.json_projected(call, move |bytes| markdown_export::decode(bytes, thinking, tools)).await?' in after
write('old.rs',common_header+'''
fn transcript_data(mut body: Value) -> Result<Value, Error> {
'''+old_data+'''
}
pub fn parse(bytes: &[u8], _thinking: bool, _tools: bool, _json: bool) -> Result<Value, Error> {
    let body = decode(bytes)?;
    transcript_data(body)
}
fn decode(bytes: &[u8]) -> Result<Value, Error> {
'''+old_decode+'''
}
'''+writer(before)+'''
pub fn output(transcript: Value, thinking: bool, tools: bool) -> Option<String> {
    written(|out| markdown(transcript, thinking, tools, out))
}
''')
write('new.rs',common_header+'''
#[path="markdown_export.rs"]
mod markdown_export;
'''+new_data+helper+'''
fn ordinary(bytes: &[u8]) -> Result<Value, Error> {
'''+ordinary_code+'''
}
fn projected(bytes: &[u8], thinking: bool, tools: bool) -> Result<Value, Error> {
    let project = move |bytes: &[u8]| markdown_export::decode(bytes, thinking, tools);
'''+project_code+'''
}
pub fn parse(bytes: &[u8], thinking: bool, tools: bool, json: bool) -> Result<Value, Error> {
    let body = if !json && (!thinking || !tools) {
        projected(bytes, thinking, tools)?
    } else {
        ordinary(bytes)?
    };
    transcript_data(body)
}
pub fn primary(bytes: &[u8], thinking: bool, tools: bool) -> serde_json::Result<Value> {
    markdown_export::decode(bytes, thinking, tools)
}
'''+writer(after)+'''
pub fn output(transcript: Value, thinking: bool, tools: bool) -> Option<String> {
    written(|out| markdown(transcript, thinking, tools, out))
}
''')
# Exact product unit-test byte strings are also checked by the phase, using
# its real old/new decoder paths including the original surrogate repair.
product_cases=section(module,'let cases: &[&[u8]] = &[','        for bytes in cases')
write('product_cases.rs','pub const PRODUCT_CASES: &[&[u8]] = '+product_cases.split('=',1)[1].strip()+'\n')
print('exact old/new decode/shape/writer/title/visitor/product cases; no compiler')
