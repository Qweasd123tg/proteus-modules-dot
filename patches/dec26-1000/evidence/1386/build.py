from pathlib import Path
import subprocess
r=Path('/workspace/scratch/3ba0fff8d310/restored')
s=Path('packages/cli-rs/crates/tui/src/routes/session/grouping.rs').read_text()
root=r/'tui-current-ce0f/packages/cli-rs/crates/tui/src/routes/session'
lst=(root/'messages/list.rs').read_text();reason=(root/'messages/reasoning/text.rs').read_text();branches=(root/'grouping/branches.rs').read_text()
def block(s,mark,offset=0):
 a=s.index(mark,offset);j=s.index('{',a)+1;n=1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='''use opencode_api::generated::*;
use opencode_ui::tool_info::{ExecuteStatus,ToolKind,canonical_tool_name,execute_call_refs,tool_metadata};
use serde_json::json;
use std::{collections::HashSet,hint::black_box};
#[derive(Clone, Copy,Debug,PartialEq,Eq,Hash)]struct MessageKey(u32);
mod footer{#[derive(Clone,Debug,PartialEq)]pub struct CacheUsage;}
mod grouping{pub(super) use super::Group;}
'''
# Keep exact Part and Group DFS; mock only detached transcript lookups not exercised.
out+='#[derive(Clone,Copy,Debug,PartialEq,Eq,Hash)]\n'+block(lst,'pub enum Part')+'\n'+block(lst,'impl Part')+'\n'
out+='#[derive(Clone,Debug,PartialEq)]\n'+block(lst,'pub enum Spec')+'\n'
for mark in ['pub enum Kind','pub enum Node','pub struct Group']:
 out+=('#[derive(Clone,Copy,Debug,PartialEq,Eq,Hash)]\n' if mark=='pub enum Kind' else '#[derive(Clone,Debug,PartialEq)]\n')+block(s,mark)+'\n'
out+='impl Group{'+block(s,'fn new(kind: Kind)')+'\n'+block(s,'fn push(&mut self, spec: Spec')+'\n'+block(s,'fn select_entries')+'\n'+block(s,'pub fn each_entry')+'\n}\n'
out+='''mod opencode_store {use super::*;pub struct Transcript;impl Transcript{pub fn keys(&self)->&[MessageKey]{&[]}pub fn position(&self,_:MessageKey)->Option<usize>{None}pub fn key(&self,_:&str)->Option<MessageKey>{None}}}
#[derive(Clone,Copy)]
'''+block(lst,"pub struct Messages<'a>")+'\n'+block(lst,"impl<'a> Messages<'a>")+'\n'
a=reason.index('const REDACTED:');b=reason.index(';',a)+1
out+='mod reasoning{'+reason[a:b]+'\n'+block(reason,'fn visible(').replace('fn visible','pub fn visible',1)+'}\n'
for mark in ['pub enum Activity','impl Activity','struct ReasoningRun','impl<\'a> ActivityReasoning','fn activity_items','fn finished_tools','pub fn activity_summary','fn busy_label','fn instruction_path_refs']:
 if mark=='struct ReasoningRun':out+='#[derive(Default)]\n'+block(s,'struct ActivityReasoning')+'\n'
 out+=block(s,mark)+'\n'
out+=block(branches,'pub(crate) fn parent(')+'\n'+Path('main.rs').read_text()
Path('fixture.rs').write_text(out)
target=r/'tui-target/debug/build';rust=str(r/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture','fixture.rs']
for p in target.glob('*/*/out'):args.extend(['-L','dependency='+str(p)])
for name,h in [('opencode_api','066912a4cea11935'),('opencode_ui','ae2f4325784e3cca'),('serde_json','1ca67bd20d90487c')]:
 f=next(target.glob(f'*/*/out/lib{name}-{h}.rlib'));args.extend(['--extern',f'{name}={f}'])
subprocess.run(args,check=True);args[9]='unit';subprocess.run(args+['--test'],check=True)
