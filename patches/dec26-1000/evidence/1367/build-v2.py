from pathlib import Path
import subprocess
r=Path('/workspace/scratch/3ba0fff8d310/restored')
terminal=(r/'tui-current-ce0f/packages/cli-rs/crates/tui/src/features/terminal_text.rs').read_text()
def block(s,mark):
 a=s.index(mark);j=(s.index('-> Finished {',a)+len('-> Finished {') if mark=='pub(crate) fn finish' else s.index('{',a)+1);n=1
 while n:
  n+=(s[j]=='{')-(s[j]=='}');j+=1
 return s[a:j]
out='use opentui::input::strip_ansi_sequences;\nuse std::hint::black_box;\nmod features {pub mod terminal_text {use memchr::memchr2_iter;\n'
for mark in ['pub(crate) fn has_ansi','fn ansi_start','fn ansi_in_dense_tail']:
 out+=block(terminal,mark)+'\n'
out+='}}\n'
for mode,path,tail in [('old','shell_output.rs.before','retained.rs.before'),('new','packages/cli-rs/crates/tui/src/routes/session/shell_output.rs','packages/cli-rs/crates/tui/src/routes/session/shell_output/retained.rs')]:
 s=Path(path).read_text();ret=Path(tail).read_text()
 out+=f'mod {mode} {{use super::*; mod retained {{'+ret+'\n} use retained::{LIMIT,Tail};\n'
 a=s.index('#[derive(Default)]\npub(crate) struct Output');b=s.index('/// What [',a)
 out+=s[a:b]
 out+=block(s,'pub(crate) struct Finished')+'\n'
 out+='impl Output {\n'+block(s,'pub(crate) fn finish')+'\n}\n'
 if mode=='new':out+=block(s,'fn discard_before_full_page')+'\n'
 out+='''pub fn produce(raw: impl IntoIterator<Item=String>, skipped:bool)->Pages{
 '''
 out+='let mut chunks=Vec::new();let mut skipped=skipped;\n'
 if mode=='new':out+='for chunk in raw {if !chunk.is_empty(){if chunk.len()>=LIMIT && !chunks.is_empty(){discard_before_full_page(&mut chunks,&chunk,&mut skipped);}chunks.push(chunk);}}\n'
 else:out+='for chunk in raw {if !chunk.is_empty(){chunks.push(chunk)}}\n'
 out+=''' Pages{chunks,cursor:100,skipped,more:false}
 }
 pub fn seed(text:String)->Output{let mut out=Output::default();if !text.is_empty(){out.tail.push(text);}out}
 pub fn out(out:&Output)->(&str,bool,i64){(out.tail.as_str(),out.truncated,out.cursor)}
 pub fn apply(out:&mut Output,pages:Pages)->(bool,bool){let f=out.finish(pages);(f.changed,f.again)}
 }
 '''
out+=Path('main.rs').read_text();Path('fixture.rs').write_text(out)
target=r/'tui-target/debug/build';rust=str(r/'rust-1.100.1/bin/rustc')
args=['taskset','-c','8',rust,'--edition=2024','-O','-C','codegen-units=1','-o','fixture','fixture.rs']
for p in target.glob('*/*/out'):
 args.extend(['-L','dependency='+str(p)])
 if list(p.glob('*.a')):args.extend(['-L','native='+str(p)])
for name,h in [('opentui','b8e2db49aee3104d'),('opencode_util','86f40ff926215f8a'),('memchr','443d177b3c11c421')]:
 f=next(target.glob(f'*/*/out/lib{name}-{h}.rlib'));args.extend(['--extern',f'{name}={f}'])
subprocess.run(args,check=True);args[9]='unit';subprocess.run(args+['--test'],check=True)
