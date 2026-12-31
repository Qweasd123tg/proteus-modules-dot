from pathlib import Path
import subprocess
d=Path('/tmp/tui-export-discard')
r=Path('/workspace/scratch/3ba0fff8d310/restored/tui-current-ce0f/packages/cli-rs/crates')
old=(d/'actions.before').read_text();new=(d/'packages/cli-rs/crates/tui/src/routes/session/actions.rs').read_text()
def stage(s):
 s=s[s.index('struct MarkdownExport'):s.index('enum TranscriptRead')]
 s=s.replace('struct MarkdownExport<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>(Value);','pub struct MarkdownExport<const LEVEL: u8, const THINKING: bool, const TOOLS: bool>(pub Value);')
 return s
formatter=old[old.index('fn written('):old.index('fn toast(')]
t=(r/'tui/src/dialogs/session_list.rs').read_text()
title=t[t.index('pub fn title('):t.index('\n}', t.index('fn title_text('))+2]
shared='''#![allow(dead_code)]\nuse serde_json::Value;use std::io::Write;use opencode_api::generated::SessionInfo;
mod dialogs {pub mod session_list {use opencode_api::generated::SessionInfo;use opencode_util::time;'''+title+'''}}\n'''
(d/'fixture.rs').write_text(shared+'mod before {use serde_json::Value;'+stage(old)+'}\nmod after {use serde_json::Value;'+stage(new)+'}\n'+formatter+'\n'+(d/'main.rs').read_text())
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'fixture'),str(d/'fixture.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
 if list(out.glob('*.a')):args.extend(['-L','native='+str(out)])
for crate,h in [('opencode_api','066912a4cea11935'),('opencode_api_types','01fc7080e802583e'),('serde_json','1ca67bd20d90487c'),('serde','5465f8fb7bda9b87'),('opencode_util','86f40ff926215f8a')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
subprocess.run(args,check=True)
