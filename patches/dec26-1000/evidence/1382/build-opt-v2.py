from pathlib import Path
import subprocess
r=Path('/workspace/scratch/3ba0fff8d310/restored')
old=Path('autocomplete.rs.before').read_text();new=Path('packages/cli-rs/crates/tui/src/prompt/autocomplete/mod.rs').read_text()
parts=(r/'tui-current-ce0f/packages/cli-rs/crates/tui/src/prompt/autocomplete/parts.rs').read_text()
def block(s,mark):
 a=s.index(mark);j=s.index('{',a)+1;n=1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='use opencode_api::generated::*;use path::Flavor;use std::{sync::Arc,hint::black_box};use serde_json::{Value,json};\n'
path=(r/'tui-current-ce0f/packages/cli-rs/crates/util/src/path.rs').read_text().split('#[cfg(test)]')[0]
parse=(r/'tui-current-ce0f/packages/cli-rs/crates/ui/src/prompt_input/parse.rs').read_text()
out+='mod path{'+path+'}\nmod parse{use super::Flavor;#[derive(Clone,Copy,Debug,PartialEq,Eq)]'+block(parse,'pub struct LineRange')+'\n'+block(parse,'pub fn file_line_range')+'\n'+block(parse,'pub fn file_url')+'\n}\n'
for mark in ['pub enum Mode','enum Action','struct Destructive','struct Item']:
 out+='#[derive(Clone,Debug)]\n'+block(old,mark)+'\n'
out+='#[derive(Clone,Copy,Debug)]\n'+block(parts,'pub enum Kind')+'\n'+block(old,'impl Item')+'\n'
# exact baseline projector body, with real read replaced by Arc input (actual store read owns equivalent Arc).
src=block(old,'fn reference_items(')
src=src[src.index('    references\n        .iter()'):]
out+='fn old_items(references: &[ReferenceInfo])->Vec<Item>{\n'+src+'\n'
# exact baseline alias path (with borrowed synthetic copy as self.search).
out+='''fn old_alias(search:&str,references:&[ReferenceInfo])->Option<String>{
 let search=search.to_owned();let base=parse::file_line_range(&search).0;
 let alias=base.split('/').next().unwrap_or_default().to_owned();
 references.iter().find(|reference|reference.hidden!=Some(true)&&reference.name==alias).map(|reference|reference.name.clone())
}\n'''
out+=block(new,'fn reference_alias')+'\n'+block(new,'fn reference_items')+'\n#[inline]\n'+block(new,'fn reference_item(')+'\n'+Path('main.rs').read_text()
out=out.replace('#[derive(Clone,Debug)]\npub enum Mode','#[derive(Clone,Copy,Debug,PartialEq,Eq)]\npub enum Mode')
Path('fixture-opt.rs').write_text(out)
target=r/'tui-target/debug/build';rust=str(r/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture-opt','fixture-opt.rs']
for p in target.glob('*/*/out'):args.extend(['-L','dependency='+str(p)])
for name,h in [('opencode_api','066912a4cea11935'),('serde_json','1ca67bd20d90487c')]:
 f=next(target.glob(f'*/*/out/lib{name}-{h}.rlib'));args.extend(['--extern',f'{name}={f}'])
subprocess.run(args,check=True);args[9]='unit-opt';subprocess.run(args+['--test'],check=True)
