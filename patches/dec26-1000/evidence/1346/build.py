from pathlib import Path
import subprocess
d=Path('/tmp/tui-static-panel')
src=Path('/workspace/scratch/3ba0fff8d310/restored/tui-current-ce0f/packages/cli-rs/crates/tui/src')
old=(d/'output.rs.before').read_text()
new=(d/'packages/cli-rs/crates/tui/src/routes/session/tools/output.rs').read_text()
text=(src/'routes/session/tools/text.rs').read_text()
dispatch=(src/'routes/session/tools/dispatch.rs').read_text()
terminal=(src/'features/terminal_text.rs').read_text()
terminal=terminal[:terminal.index('#[cfg(test)]')]
props=dispatch[dispatch.index('    pub fn output(&self)'):dispatch.index('    pub fn status(&self)')]
sections=old[old.index('// Visibility and equivalence'):old.index('/// Large shell snapshots')]
pre='''use std::borrow::Cow;
use std::cell::{RefCell,Cell};
use std::rc::Rc;
use opencode_api::generated::{SessionID,SessionMessageAssistantTool,SessionMessageAssistantToolState,ToolContent};
use opencode_ui::tool_info::ToolInput;
pub struct Props<'a> {message:&'a str,part:&'a SessionMessageAssistantTool,input:ToolInput<'a>,content:Option<Cow<'a,[ToolContent]>>}
impl<'a> Props<'a>{
 fn new(message:&'a str,part:&'a SessionMessageAssistantTool)->Self {
  let content=Some(opencode_ui::tool_info::tool_display_content(&part.state));
  Self{message,part,input:ToolInput::of(&part.state),content}
 }
 fn error(&self)->Option<&str>{match &self.part.state{SessionMessageAssistantToolState::Error(s)=>Some(&s.error.message),_=>None}}
'''+props+'}\n'+'''struct Lookup;
impl Lookup { fn key(&self,message:&str)->Option<u32>{ (message=="message").then_some(8) } }
struct Data{ revision:Option<u64>}
impl Data{fn flushed_revision(&self)->Option<u64>{self.revision}}
struct Tui{data:Data}
struct Context<'a>{session:&'a SessionID,width:usize,text_append_message:Option<u32>,lookup:Lookup,tui:Tui}
impl Context<'_>{fn content_width(&self)->usize{self.width}}
struct Block{key:String,width:usize,part:&'static str,text:String,failed:bool}
'''
output='#![allow(dead_code,unused_imports)]\nmod text{'+text+'}\nmod terminal{'+terminal+'}\n'
for name,source in [('old',old),('new',new)]:
 fn=source[source.index('    pub(super) fn show_tool('):source.index('    pub(super) fn show_code(')]
 certificate='' if name=='old' else source[source.index('/// A content projection last shown'):source.index('/// Bodies are built only for open rows')]
 # actual comparison from source show_shared before native allocation; fallback mimic the same owning strings.
 start=source.index('        let result = strip_ansi(result);',source.index('fn show_shared('))
 end=source.index('        let mut previous: Vec<_>',start)
 body=source[start:end]
 body=body.replace('block.text.as_str()','block.text.as_str()')
 clear='self.tool_projection.take();' if name=='new' else ''
 field=',tool_projection:Cell<Option<Box<ToolProjection>>>' if name=='new' else ''
 init=',tool_projection:Cell::new(None)' if name=='new' else ''
 call='self.show_tool(cx,props,failed,code_mode)' if name=='new' else 'self.show_tool(cx.width,props,failed,code_mode.then(||props.input.get("code").str()).flatten())'
 output+='mod '+name+'{\n'+pre+'use super::{terminal::strip_ansi,text};\n'+sections+certificate+f'''
 pub struct Panel{{blocks:RefCell<Vec<Rc<Block>>>{field}}}
 impl Panel {{
 pub fn new()->Self{{Self{{blocks:RefCell::default(){init}}}}}
 '''+fn+f'''
 fn show_code(&self,key:&str,width:usize,result:Cow<'_,str>,error:Option<&str>,failed:bool,code:Option<&str>) {{
 {clear}
 '''+body+'''
 // Real Panel retains matched sections and constructs only unmatched UI blocks.
 // Here exercise exact raw selection, cleaning and section comparisons; no native widgets.
 let mut previous:Vec<_>=self.blocks.take().into_iter().map(Some).collect();
 let blocks=sections.into_iter().zip(matches).filter_map(|(section,matched)| {
 let (part,text,failed)=section?;
 Some(matched.and_then(|i|previous[i].take()).unwrap_or_else(||Rc::new(Block{key:key.into(),width,part,text:compact_section(text),failed})))
 }).collect();
 self.blocks.replace(blocks);
 }
 pub fn update(&self,session:&SessionID,revision:Option<u64>,hint:bool,part:&SessionMessageAssistantTool,width:usize,failed:bool,code_mode:bool){
 let ctx=Context{session,width,text_append_message:hint.then_some(8),lookup:Lookup,tui:Tui{data:Data{revision}}};
 let props=Props::new("message",part);
 let cx=&ctx;let props=&props;
 '''+call+''';
 }
 pub fn snapshot(&self)->Vec<(&'static str,String,bool,usize)>{self.blocks.borrow().iter().map(|b|(b.part,b.text.clone(),b.failed,b.width)).collect()}
 }
 }\n'''
output+=(d/'main.rs').read_text()
(d/'fixture.rs').write_text(output)
root=Path('/workspace/scratch/3ba0fff8d310/restored')
base=root/'tui-target/debug/build'
rust=str(root/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'fixture'),str(d/'fixture.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
 if list(out.glob('*.a')):args.extend(['-L','native='+str(out)])
for crate,hash in [('opentui','b8e2db49aee3104d'),('serde_json','1ca67bd20d90487c'),('memchr','443d177b3c11c421'),('opencode_api','066912a4cea11935'),('opencode_ui','ae2f4325784e3cca')]:
 file=next(base.glob(f'*/*/out/lib{crate}-{hash}.rlib'));args.extend(['--extern',f'{crate}={file}'])
subprocess.run(args,check=True)
args[9]=str(d/'unit');subprocess.run(args+['--test'],check=True)
