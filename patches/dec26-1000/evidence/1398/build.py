from pathlib import Path
import subprocess
d=Path('/tmp/tui-gallery-projection-v2')
s=(d/'scan.rs.new').read_text();m=(d/'model.rs.new').read_text()
stamp=s[s.index('pub(super) struct ProjectionStamp'):s.index('pub(crate) struct Scan')]
revert=s[s.index('#[derive(Default)]\nstruct Revert'):s.index('\nimpl Scan')]
arr=s[s.index('fn arrange('):s.index('/// Every image and video')]
methods=s[s.index('    fn projection_changes('):s.index('    /// Its gallery,')]
header='''#![allow(dead_code,unused_imports)]
mod model {
'''+m+'''\n}
use std::{collections::HashSet,rc::Rc};
use model::{MediaItem,MediaKind};
use opencode_api::generated::*;
type Group=(String,Option<Vec<MediaItem>>);
struct Scan{projection:Rc<()>,head:Option<String>,revert:Revert,groups:Vec<Group>}
struct Page{groups:Vec<Group>,head:Option<String>,revert:Revert,next:Option<(String,bool)>,found:HashSet<String>}
'''
native=m[m.index('    #[test]\n    fn selection_certificate_observes'):m.index('    #[test]\n    fn streaming_data_uri_digest')]
native=native.replace('    #[test]\n    fn selection_certificate_observes_memo_evictions_and_unresolved_data()', 'fn verify_memo()').replace('fn verify_memo() {','fn verify_memo() {\n use model::*;')
(d/'fixture.rs').write_text(header+stamp.replace('pub(super)','pub')+revert+arr+'impl Scan{\n'+methods+'}\n'+native+(d/'main.rs').read_text())
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'fixture'),str(d/'fixture.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
 if list(out.glob('*.a')):args.extend(['-L','native='+str(out)])
for crate,h in [('opencode_api','066912a4cea11935'),('opencode_ui','ae2f4325784e3cca'),('serde_json','1ca67bd20d90487c'),('serde','5465f8fb7bda9b87'),('opencode_util','4ba03ccc66059fa7'),('base64','5dc7752661459934'),('indexmap','e9f8c42f0dd4586b'),('memchr','443d177b3c11c421'),('regex','f71588ca95679f2f')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
subprocess.run(args,check=True)
