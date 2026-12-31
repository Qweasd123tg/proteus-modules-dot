from pathlib import Path
import subprocess
d=Path('/tmp/tui-markdown-project')
r=Path('/workspace/scratch/3ba0fff8d310/restored/tui-current-ce0f/packages/cli-rs/crates')
s=(d/'packages/cli-rs/crates/tui/src/routes/session/actions.rs').read_text()
stage=s[s.index('struct MarkdownExport'):s.index('enum TranscriptRead')]
before=(d/'before.rs').read_text()
formatter=before[before.index('fn written('):before.index('fn toast(')]
t=(r/'tui/src/dialogs/session_list.rs').read_text()
title=t[t.index('pub fn title('):t.index('\n}', t.index('fn title_text('))+2]
shared='''#![allow(dead_code)]\nuse serde_json::Value;use std::io::Write;use opencode_api::generated::SessionInfo;
mod dialogs {pub mod session_list {use opencode_api::generated::SessionInfo;use opencode_util::time;'''+title+'''}}\n'''
(d/'fixture.rs').write_text(shared+stage+'\n'+formatter+'\n'+(d/'main.rs').read_text())
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'fixture'),str(d/'fixture.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
 if list(out.glob('*.a')):args.extend(['-L','native='+str(out)])
for crate,hash in [('opencode_api','066912a4cea11935'),('opencode_api_types','01fc7080e802583e'),('serde_json','1ca67bd20d90487c'),('serde','5465f8fb7bda9b87'),('opencode_util','86f40ff926215f8a')]:
 file=next(base.glob(f'*/*/out/lib{crate}-{hash}.rlib'));args.extend(['--extern',f'{crate}={file}'])
subprocess.run(args,check=True)
