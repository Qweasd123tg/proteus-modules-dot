from pathlib import Path
import subprocess
old=Path('list.rs.before').read_text()
new=Path('packages/cli-rs/crates/plugin/src/list.rs').read_text()
shell=Path('packages/cli-rs/crates/plugin/src/reconcile.rs').read_text()
def block(s,mark):
 a=s.index(mark);i=s.index('{',a);n=1;j=i+1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='''use opencode_plugin_abi::v2::{Node,Source,ListItem};\n'''
out+=block(shell,'pub(crate) fn shell')+'\n'
for name,s in [('old',old),('new',new)]:
 out+=f'mod {name} {{use super::*;\n'+block(s,'fn write_out(').replace('fn write_out(','pub fn write_out(',1)+'\n}\n'
out+=block(new,'#[cfg(test)]\nmod write_out_tests').replace('use super::*;', 'use super::*; use new::write_out;')+'\n'
out+=(Path('main.rs').read_text());Path('fixture.rs').write_text(out)
root=Path('/workspace/scratch/3ba0fff8d310/restored')
target=root/'tui-target/debug/build';rust=str(root/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture','fixture.rs']
for p in target.glob('*/*/out'):
 args.extend(['-L','dependency='+str(p)])
 if list(p.glob('*.a')):args.extend(['-L','native='+str(p)])
f=next(target.glob('*/*/out/libopencode_plugin_abi-8f5b5272db42ce07.rlib'));args.extend(['--extern',f'opencode_plugin_abi={f}'])
subprocess.run(args,check=True)
args[9]='unit';subprocess.run(args+['--test'],check=True)
