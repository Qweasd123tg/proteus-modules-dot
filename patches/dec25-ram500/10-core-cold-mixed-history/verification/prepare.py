#!/usr/bin/env python3
"""Build the frozen production projection over a synthetic, rewindable file source.
Usage: python3 prepare.py <before-Core-checkout> <patched-Core-checkout> <empty-work-dir>
"""
import sys, textwrap, json
from pathlib import Path
here=Path(__file__).resolve().parent
before,after,work=(Path(p).resolve() for p in sys.argv[1:])
def prepare(source,name,old):
 root=source/'crates/proteus-core/src'
 dest=work/name
 ds=dest/'src'
 def read(f):return (root/f).read_text()
 def write(f,s):
  p=ds/f
  p.parent.mkdir(parents=True,exist_ok=True)
  p.write_text(s)
 for f in ('app_server/transcript/rows.rs','app_server/transcript/journal/metrics.rs','app_server/transcript/journal/timestamps.rs','core/session_store/remote/plain_history.rs','core/session_store/remote/view/text_rows.rs'):
  write(f,read(f))
 if not old:
  f='core/session_store/remote/view/text_rows/mixed.rs'
  write(f,read(f))
 def cut(s,first,last):
  i=s.index(first)
  return s[:i]+s[s.index(last,i):]
 t=read('app_server/transcript.rs')
 t=cut(t,'pub(crate) use journal::{','pub use proteus_contracts').replace('mod journal;','pub(crate) mod journal;')
 write('app_server/transcript.rs',t)
 t=cut(read('app_server/transcript/journal.rs'),'mod source;','mod timestamps;').replace('mod timestamps;', 'pub(crate) mod source;\nmod timestamps;')
 write('app_server/transcript/journal.rs',t)
 f='app_server/transcript/journal/source.rs'
 original=read(f)
 t=original[:original.index('/// Display only. The bounded storage tail')]
 b=(here/'bench.rs').read_text()
 if old:
  b=b.replace(',MixedRow','')
  i=b.index('    let rows = if mode==');j=b.index('    let ms=now.',i)
  b=b[:i]+'    let rows=journal_transcript_for_startup(&mut source,&[],&mut |_,_|{}).unwrap();\n'+b[j:]
  b='\n'.join(l for l in b.splitlines() if 'DisplayRows::Mixed(rows)=>' not in l)+'\n'
  entry='pub(crate) fn run(){bench()}'
 else:
  i=original.index('    fn compare_mixed_owners_and_late_image()')
  j=original.index('\n    #[test]',i)
  entry=textwrap.dedent(original[i:j])+'\npub(crate) fn run(){if std::env::args().len()>1 {bench()} else {compare_mixed_owners_and_late_image();println!("parity and ownership: OK")}}'
 write(f,t+b+entry)
 write('main.rs',(here/'harness.rs').read_text())
 deps=source/'crates'
 (dest/'Cargo.toml').write_text(f'''[package]
name = "{name}"
edition = "2024"
version = "0.1.0"
[dependencies]
anyhow = "1"
serde = {{version = "1", features = ["derive"]}}
serde_json = {{version = "1", features = ["preserve_order"]}}
proteus-contracts = {{path = {json.dumps(str(deps/"proteus-contracts"))}}}
proteus-session-semantics = {{path = {json.dumps(str(deps/"proteus-session-semantics"))}}}
''')
 (dest/'Cargo.lock').write_bytes((source/'Cargo.lock').read_bytes())
prepare(before,'mixed_before',True);prepare(after,'mixed_probe',False)
