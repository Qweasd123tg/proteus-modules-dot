from pathlib import Path
d=Path('<PHASE_ROOT>/tui-subagent-content-projection-v4')
r=Path('<RESTORED_ROOT>/tui-current-ce0f/packages/cli-rs/crates')
p=d/'after/packages/cli-rs/crates/tui/src/composer/subagents.rs'
s=p.read_text()
def between(src,a,b):
    i=src.index(a);j=src.index(b,i+len(a));return src[i:j]
src='''use opencode_api::generated::*;
use opencode_store::{Data, Options, Changes, Dirty, SessionStatus, State as Store};
use opencode_api::{client::Client,memory::Memory};
use regex::Regex;
use std::{collections::{HashSet,HashMap},sync::{Arc,LazyLock},time::Instant,hint::black_box};
use serde_json::{Value,json};
use opencode_util::time;
const ROWS: usize = 5;
'''
src+=between(s,'static AGENT:', '#[derive(Default)]').replace('pub(super) struct Entry','struct Entry')
src+=between(s,'#[derive(Default)]','impl State {').replace('pub(super) struct State','struct State')
src+='impl State {\n'+between(s,'    fn reusable(','    fn visible_rows(')+between(s,'    fn move_to(','/// The entries the filter keeps,')+'\n'
src=src.replace('super::ROWS','ROWS')
src+=between(s,'fn project_entries(','pub(super) fn commands(')
src+=between(s,'fn entry(','#[cfg(test)]').replace('crate::dialogs::session_list::title','title').replace('opencode_ui::tool_info::titlecase','titlecase')
src+=between((r/'tui/src/dialogs/session_list.rs').read_text(),'pub fn title(session:', 'pub fn project_name(')
src+=between((r/'ui/src/tool_info.rs').read_text(),'pub fn titlecase(', '\n}',)+ '\n}\n'
src+=between((r/'tui/src/composer/mod.rs').read_text(),'fn clamp_offset(', 'fn split_border(')
src+=(d/'fixture_body.rs').read_text()
(d/'linked.rs').write_text(src)
build=(Path('<PHASE_ROOT>/tui-open-attention-next/build-linked.py').read_text()
    .replace('<PHASE_ROOT>/tui-open-attention-next','<PHASE_ROOT>/tui-subagent-content-projection-v4'))
# Reuse pinned regex and utility rlibs from target, not whole TUI.
build=build.replace("('serde_json','1ca67bd20d90487c')", "('serde_json','1ca67bd20d90487c'),('opencode_util','4ba03ccc66059fa7')")
build=build.replace("env=os.environ.copy()", """rg=next(base.glob('*/*/out/libregex-*.rlib'));args.extend(['--extern',f'regex={rg}'])
env=os.environ.copy()""")
(d/'build-linked.py').write_text(build)
