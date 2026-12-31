from pathlib import Path
import subprocess
d=Path('/tmp/tui-execute-pane')
src=Path('/workspace/scratch/3ba0fff8d310/restored/tui-current-ce0f/packages/cli-rs/crates/tui/src')
text=(src/'routes/session/tools/text.rs').read_text()
pre='''use std::rc::{Rc, Weak};
use std::sync::Arc;
use opencode_api::generated::{SessionMessageAssistantTool, SessionMessageAssistantToolState};
use opencode_ui::tool_info::ToolInput;
use opencode_ui::locale::duration;
use opencode_ui::theme::Theme;
use opentui::syntax::SyntaxTheme;
use opentui::input::strip_ansi_sequences;
use opentui::prelude::*;
use serde_json::{Value,json};
use text::Files;
use opencode_ui::dialog::DIALOG_INSET;
mod text {'''+text+'}\n'
old=(d/'execute.rs.before').read_text()
new=(d/'packages/cli-rs/crates/tui/src/dialogs/execute.rs').read_text()
out='#![allow(dead_code, unused_imports)]\n'
for name,s in [('old',old),('new',new)]:
 s=s[s.index('#[derive(Clone)]\nstruct Shown'):]
 before=s.index('#[cfg(test)]\nmod sizing_tests')
 if name=='old':s=s[:before]
 out+=f'mod {name} '+ '{\n'+pre+s+'\n'+(d/f'{name}.rs').read_text()+'\n}\n'
out+=(d/'main.rs').read_text()
(d/'fixture.rs').write_text(out)
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'fixture'),str(d/'fixture.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
 if list(out.glob('*.a')):args.extend(['-L','native='+str(out)])
for crate,hash in [('opencode_api','066912a4cea11935'),('opencode_ui','ae2f4325784e3cca'),('serde_json','1ca67bd20d90487c'),('memchr','443d177b3c11c421'),('opentui','b8e2db49aee3104d'),('opencode_local','516b21ad8ee4b354')]:
 file=next(base.glob(f'*/*/out/lib{crate}-{hash}.rlib'));args.extend(['--extern',f'{crate}={file}'])
subprocess.run(args,check=True)
args[6]=str(d/'unit');subprocess.run(args+['--test'],check=True)
