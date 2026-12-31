from pathlib import Path
import subprocess
r=Path('/workspace/scratch/3ba0fff8d310/restored')
old=Path('inbox.rs.before').read_text()
new=Path('packages/cli-rs/crates/store/src/inbox.rs').read_text()
oldm=Path('messages.rs.before').read_text();newm=Path('packages/cli-rs/crates/store/src/messages.rs').read_text()
def block(s,mark):
 a=s.index(mark);j=s.index('{',a)+1;n=1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='use opencode_api::generated::*;use std::{collections::HashSet,hint::black_box};\n'
out+='''#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]struct MessageKey(u32);
struct PartIndex {message:MessageKey}
struct Transcript{items:Vec<SessionMessageInfo>,keys:Vec<MessageKey>,streaming:HashSet<(MessageKey,u8)>,parts:Option<Box<PartIndex>>}
impl Transcript {
 fn id_position(&self,id:&str)->Option<usize>{self.items.iter().rposition(|item|item.id()==id)}
 fn append(&mut self,item:SessionMessageInfo)->bool{self.items.push(item);true}
'''+block(newm,'pub fn get(')+'\n'+block(oldm,'pub(crate) fn upsert(')+'\n'+'#[inline(never)]\n'+block(newm,'pub(crate) fn refresh_plain_inbox(')+'\n}\n'
out+='''struct Record{transcript:Option<Transcript>,pending:Vec<SessionInboxInfo>}
struct Sessions{record:Record}
impl Sessions{fn entry(&mut self,_:&str)->usize{0}}
impl std::ops::Index<usize> for Sessions{type Output=Record;fn index(&self,_:usize)->&Record{&self.record}}
impl std::ops::IndexMut<usize> for Sessions{fn index_mut(&mut self,_:usize)->&mut Record{&mut self.record}}
struct Touched;impl Touched{const PENDING:usize=1;}
struct State{sessions:Sessions,changes:usize,eligible:bool}
impl State{
 fn is_missing(&self,_:&str)->bool{false}
 fn can_upsert_message(&self,_:&SessionID,_:&str)->bool{self.eligible}
 fn touch_key(&mut self,_:usize,_:usize){self.changes+=1}
 fn touch_message(&mut self,_:usize,_:MessageKey){self.changes+=1}
 fn upsert_message_allowed(&mut self,_:&SessionID,row:SessionMessageInfo){self.sessions[0].transcript.as_mut().unwrap().upsert(row);self.changes+=1;}
}
'''
out+=block(old,'fn projected_row(')+'\n'+block(old,'pub fn row(')+'\n'
out+='impl State{'+block(old,'pub(crate) fn admit_local(').replace('fn admit_local','fn admit_old',1)+'\n'+block(new,'pub(crate) fn admit_local(').replace('fn admit_local','fn admit_new',1)+'\n}\n'
out+=Path('main-admit.rs').read_text();Path('fixture-admit.rs').write_text(out)
target=r/'tui-target/debug/build';rust=str(r/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture-admit','fixture-admit.rs']
for p in target.glob('*/*/out'):args.extend(['-L','dependency='+str(p)])
for name,h in [('opencode_api','066912a4cea11935'),('serde_json','1ca67bd20d90487c')]:
 f=next(target.glob(f'*/*/out/lib{name}-{h}.rlib'));args.extend(['--extern',f'{name}={f}'])
subprocess.run(args,check=True);args[9]='unit-admit';subprocess.run(args+['--test'],check=True)
