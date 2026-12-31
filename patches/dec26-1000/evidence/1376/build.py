from pathlib import Path
import subprocess
r=Path('/workspace/scratch/3ba0fff8d310/restored')
s=Path('packages/cli-rs/crates/tui/src/dialogs/usage.rs').read_text()
old=Path('usage.rs.before').read_text()
model=(r/'tui-current-ce0f/packages/cli-rs/crates/tui/src/dialogs/model.rs').read_text()
def block(s,mark):
 a=s.index(mark);j=s.index('{',a)+1;n=1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='use opencode_api::generated::*;use std::{collections::{HashMap,HashSet},hint::black_box};\n'
out+='mod dialogs{pub mod model {use super::super::*;'+block(model,'pub fn is_free')+'}}\n'
out+=s[s.index('/// One limit on a model'):s.index('/// `formatReset`')]
out+=block(s,'fn limit_models')+'\n'+block(s,'fn list(')+'\n'
out+=block(old,'fn limit_models').replace('fn limit_models','fn old_limit_models',1)+'\n'
tests=s[s.index('#[cfg(test)]\nmod prompt_label_tests'):]
tests=tests.replace('#[cfg(test)]\n','',1).replace('    fn model()','    pub fn model()').replace('    fn provider(','    pub fn provider(').replace('    fn limits()','    pub fn limits()')
out+=tests+'\n'+Path('main.rs').read_text();Path('fixture.rs').write_text(out)
target=r/'tui-target/debug/build';rust=str(r/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture','fixture.rs']
for p in target.glob('*/*/out'):
 args.extend(['-L','dependency='+str(p)])
for name,h in [('opencode_api','066912a4cea11935'),('serde_json','1ca67bd20d90487c')]:
 f=next(target.glob(f'*/*/out/lib{name}-{h}.rlib'));args.extend(['--extern',f'{name}={f}'])
subprocess.run(args,check=True);args[9]='unit';subprocess.run(args+['--test'],check=True)
