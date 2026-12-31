from pathlib import Path
import subprocess,os
d=Path('/tmp/tui-parent-native-ab')
r=Path('/workspace/scratch/3ba0fff8d310/restored/tui-current-ce0f/packages/cli-rs/crates/tui/src/routes/session')
l=(d/'list.pre').read_text();g=(d/'grouping.pre').read_text();f=(r/'messages/footer.rs').read_text()
b=(d/'branches.post').read_text()
def take(s,a,z):
 i=s.index(a);return s[i:s.index(z,i)]
out='''#![allow(dead_code)]
use opencode_api::generated::*;
use opencode_store::{MessageKey,State};
use opencode_local::cli_config::{Info,Grouping,Verbosity};
use serde_json::json;
use std::{collections::{HashSet,HashMap},cell::{Cell,RefCell},rc::Rc,time::Duration};
mod grouping {
use super::*;
'''
# Exact Kind/Node/Group layout without methods not needed in this benchmark.
kind=take(g,'#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]\npub enum Kind','impl Kind')
node=take(g,'#[derive(Clone, Debug, PartialEq)]\npub enum Node','impl Group')
out+=kind+node+'}\nmod footer{use super::*;'
i=f.rfind('#[derive',0,f.index('pub struct CacheUsage'));j=f.index('\n}',f.index('impl CacheUsage'))+2
out+=f[i:j]
i=f.index('pub fn total(');j=f.index('\n}',i)+2;out+=f[i:j]+'}\n'
out+=take(l,'#[derive(Clone, Default)]\npub struct Toggles','struct Paint')
out+=take(l,'struct Visible<','/// What `reduce` and')
out+=take(l,'fn blank(text:','/// What rows read')
out+=take(l,'#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]\npub enum Part','/// Which row a widget shows')
out+=take(l,'#[derive(Default)]\nstruct TurnRows','/// A row\'s wrapper')
out+=take(g,"fn tool<'a>(", '/// One assistant can contain many separate reasoning parts.')
out+=take(g,'pub const DEFAULT_VERBOSITY','    fn open_by_default')+'}\n'
out+=take(b,'pub(crate) fn parent(', '#[cfg(test)]')
a=b.index('#[cfg(all(test, target_os = "linux"))]\nimpl Settings')
out+=b[a:].replace('#[cfg(all(test, target_os = "linux"))]\n','')
# Exact native fixture main, replacing only test linkage and grouping re-export.
lp=(d/'list.post').read_text()
a=lp.index('    fn assistant(id:');z=lp.index('    #[cfg(target_os = "linux")]',a)
out+=lp[a:z]
a=lp.index('    fn native_branch_horizon_ab_uses_real_transcript_keys_and_projected_rows()')
z=lp.index('    #[test]\n    fn usage_events',a)
out+=lp[a:z].replace('fn native_branch_horizon_ab_uses_real_transcript_keys_and_projected_rows()', 'fn main()').replace('grouping::native_branch_ab(', 'native_branch_ab(')
(d/'linked.rs').write_text(out.replace('pub(super) fn settled','fn settled'))
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'linked'),str(d/'linked.rs')]
for libdir in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(libdir)])
 if list(libdir.glob('*.a')):args.extend(['-L','native='+str(libdir)])
for crate,h in [('opencode_api','066912a4cea11935'),('opencode_store','ed72e5b59f36a30e'),('opencode_local','516b21ad8ee4b354'),('tokio','fc040981a7e67360'),('serde_json','1ca67bd20d90487c')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
env=os.environ.copy();env['LIBRARY_PATH']='/workspace/scratch/3ba0fff8d310/restored/tui-sysroot/usr/lib/x86_64-linux-gnu'
p=subprocess.run(args,env=env);raise SystemExit(p.returncode)
