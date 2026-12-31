from pathlib import Path
import subprocess
s0=Path('reconcile.rs.before').read_text();s1=Path('packages/cli-rs/crates/plugin/src/reconcile.rs').read_text()
def block(s,mark):
 a=s.index(mark);i=s.index('{',a);n=1;j=i+1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='''#![allow(dead_code)]
use std::collections::HashMap;
use opencode_plugin_abi::v2::{Node,Source,PartRef};
'''
for name,s in [('old',s0),('new',s1)]:
 out+=f'mod {name} {{ use super::*;\n'
 out+=block(s,'#[derive(Clone, Debug)]\npub(crate) struct Held')+'\n'
 out+='''struct Mounted{node:Node,children:Vec<Mounted>,dynamic:bool}
 pub struct Tree{nodes:Vec<Mounted>,ids:HashMap<String,Held>}
 '''
 out+=block(s,"fn find<'a>")+'\n'
 out+='''impl Tree {
  pub fn new(n:usize,dynamic:usize,early:bool,nested:bool)->Self{
   let mut ids=HashMap::new();let mut nodes=Vec::new();
   for i in 0..n {
    let dynamic=if early {i<dynamic}else{i>=n-dynamic};
    let id=format!("card-{i:06}");
    let node=if dynamic{Node::Markdown{id:Some(id.clone()),source:Source::PartOutput(PartRef{session:"s".into(),part:id.clone()})}}
      else{Node::column(vec![]).with_id(id.clone())};
    ids.insert(id,Held{above:nested.then(||"root".to_owned()),depth:1,nodes:1,item:None,'''+('dynamic,' if name=='new' else '')+'''});
    nodes.push(Mounted{node,children:vec![],dynamic});
   }
   if nested{
    let dynamic=dynamic!=0;
    ids.insert("root".to_owned(),Held{above:None,depth:2,nodes:(n+1) as u64,item:None,'''+('dynamic,' if name=='new' else '')+'''});
    nodes=vec![Mounted{node:Node::column(vec![]).with_id("root"),children:nodes,dynamic}];
   }
   Self{ids,nodes}
  }
  #[inline(never)] pub fn query(&self,keys:&[String])->(usize,u64){
   let mut found=0;let mut held_nodes=0;
   '''+''+'''
   for key in keys{
    let Some(held)=self.ids.get(key)else{continue};
    held_nodes+=held.nodes;
    if '''+('held.dynamic && find(&self.nodes,key).is_some()' if name=='new' else 'find(&self.nodes,key).filter(|node|node.dynamic).is_some()')+'''{found+=1;}
   }
   (found,held_nodes)
  }
 }
 }
 '''
out+=(Path('main.rs').read_text())
Path('fixture.rs').write_text(out)
root=Path('/workspace/scratch/3ba0fff8d310/restored')
target=root/'tui-target/debug/build';rust=str(root/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture','fixture.rs']
for p in target.glob('*/*/out'):
 args.extend(['-L','dependency='+str(p)])
 if list(p.glob('*.a')):args.extend(['-L','native='+str(p)])
f=next(target.glob('*/*/out/libopencode_plugin_abi-8f5b5272db42ce07.rlib'));args.extend(['--extern',f'opencode_plugin_abi={f}'])
subprocess.run(args,check=True)
args[9]='unit';subprocess.run(args+['--test'],check=True)
