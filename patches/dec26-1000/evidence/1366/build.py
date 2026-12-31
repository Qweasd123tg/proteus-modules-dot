from pathlib import Path
import subprocess
old=Path('surface.rs.before').read_text()
new=Path('packages/cli-rs/crates/plugin/src/surface.rs').read_text()
start=old.index('#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]\npub(crate) enum ImageKey')
end=old.index('\nthread_local!', start)
def block(s,mark):
 a=s.index(mark);j=s.index('{',a)+1;n=1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='use std::{cell::RefCell,collections::{HashMap,HashSet}};\nuse opencode_plugin_abi::v2::{Source,ContentRef,Node};\n'+old[start:end]
for mode,s in [('old',old),('new',new)]:
 out+='\nmod '+mode+' { use super::*; impl Pictures { '+block(s,'pub(crate) fn keep_shown') .replace('fn keep_shown','fn '+mode+'_keep_shown',1)+'}}\n'
out+=Path('main.rs').read_text()
Path('fixture.rs').write_text(out)
root=Path('/workspace/scratch/3ba0fff8d310/restored')
target=root/'tui-target/debug/build';rust=str(root/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture','fixture.rs']
for p in target.glob('*/*/out'):
 args.extend(['-L','dependency='+str(p)])
 if list(p.glob('*.a')):args.extend(['-L','native='+str(p)])
f=next(target.glob('*/*/out/libopencode_plugin_abi-8f5b5272db42ce07.rlib'));args.extend(['--extern',f'opencode_plugin_abi={f}'])
subprocess.run(args,check=True);args[9]='unit';subprocess.run(args+['--test'],check=True)
