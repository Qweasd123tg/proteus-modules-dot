from pathlib import Path
import subprocess
d=Path('/tmp/tui-execute-copy')
old=(d/'execute.rs').read_text();new=(d/'execute.rs.new').read_text()
h='''#![allow(dead_code,unused_imports)]
use std::rc::Rc;
use std::cell::RefCell;
use std::borrow::Cow;
use opentui::input::strip_ansi_sequences;
'''
for label,s in [('old',old),('new',new)]:
 copy=s[s.index('    fn copy_text('):s.index('/// Opens the prepared display snapshot')]
 clean=s[s.index('    fn cleaned_output('):s.index('#[derive(Clone, Copy, PartialEq)]\nenum Phase')]
 phase=s[s.index('#[derive(Clone, Copy, PartialEq)]\nenum Phase'):s.index('impl Phase')]
 enum_copy=s[s.index('enum CopyText'):s.index('#[derive(Clone, Copy)]\nenum Draw')] if label=='new' else ''
 ret='x.as_str()' if label=='new' else 'x.as_ref()'
 h+=f'''mod {label} {{
use super::*;
#[derive(Clone,Copy)] pub enum Copied{{Code,Output}}
pub struct Live{{pub snapshot:RefCell<Option<Snapshot>>,given:Option<Shown>}}
pub struct Snapshot{{pub code:Option<Rc<String>>,output:Option<String>,phase:Phase}}
struct Shown{{code:Option<Rc<String>>,text:Option<String>}}
{phase}
{enum_copy}
impl Snapshot{{
{clean}
impl Live{{
{copy}
impl Live {{
 pub fn make(code:Option<Rc<String>>,output:Option<String>,given:bool,completed:bool)->Self{{
 if given{{Self{{snapshot:RefCell::new(None),given:Some(Shown{{code,text:output}})}}}}
 else {{Self{{snapshot:RefCell::new(Some(Snapshot{{code,output,phase:Phase::Finished{{failed:false,completed,took_ms:None}}}})),given:None}}}}
 }}
 pub fn copy<R>(&self,kind:usize,f:impl FnOnce(Option<&str>)->R)->R{{
 let result=self.copy_text(if kind==0{{Copied::Code}}else{{Copied::Output}});
 f(result.as_ref().map(|x|{ret}))
 }}
}}
}}
'''
(d/'fixture.rs').write_text(h+(d/'main.rs').read_text())
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'fixture'),str(d/'fixture.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
 if list(out.glob('*.a')):args.extend(['-L','native='+str(out)])
for crate,h in [('opentui','b8e2db49aee3104d')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
subprocess.run(args,check=True)
