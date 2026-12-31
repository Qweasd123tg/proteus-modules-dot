from pathlib import Path
import subprocess
s=Path('packages/cli-rs/crates/plugin/src/claim.rs').read_text()
helper=s[s.index('enum PartSnapshot {'):s.index('\nstruct Core {')]
test=s[s.index('#[cfg(test)]\nmod part_snapshot_tests'):]
test=test.replace('    fn fence(', '    pub fn fence(').replace('    fn tool(', '    pub fn tool(')
test=test.replace('#[cfg(test)]\n','',1)
out='use std::{cell::RefCell,rc::Rc};\nuse opencode_plugin_abi::claim::{Part,FencePart,ToolPart,State};\n'+helper+'\n'+test+'\n'+Path('main.rs').read_text()
Path('fixture.rs').write_text(out)
root=Path('/workspace/scratch/3ba0fff8d310/restored')
target=root/'tui-target/debug/build';rust=str(root/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture','fixture.rs']
for p in target.glob('*/*/out'):
 args.extend(['-L','dependency='+str(p)])
 if list(p.glob('*.a')):args.extend(['-L','native='+str(p)])
for name,hash in [('opencode_plugin_abi','8f5b5272db42ce07'),('serde_json','1ca67bd20d90487c')]:
 f=next(target.glob(f'*/*/out/lib{name}-{hash}.rlib'));args.extend(['--extern',f'{name}={f}'])
subprocess.run(args,check=True)
args[9]='unit';subprocess.run(args+['--test'],check=True)
