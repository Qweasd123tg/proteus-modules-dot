from pathlib import Path
import json, os, subprocess, sys
D=Path(__file__).resolve().parent; W=D.parent
probe_root=Path(sys.argv[1]).resolve(strict=True)
target=W/'pr11e2e72-desktop-resume/exact/src'
c=(target/'conversations.rs').read_text()
dto=c[c.index('#[derive(Clone, Debug, Serialize, Deserialize)]\n#[serde(deny_unknown_fields)]\npub(crate) struct SavedProteusSelection'):c.index('impl ConversationSummary {',c.index('pub(crate) struct SavedProteusSelection'))]
exact=(target/'api/exact_resume.rs').read_text()
request=exact[exact.index('#[derive(Serialize)]'):exact.index('/// Created only')]
response=exact[exact.index('fn checked_response('):]
source='''use anyhow::{Context, Result, ensure};
use proteus_contracts::app_protocol::{StdioOutput,http::SessionOpened};
use std::{path::{Path,PathBuf}, io::Read};
use serde::{Serialize, Deserialize};
''' + dto + request + response + '''
#[derive(Deserialize)]
struct Case {
 id: String, session_dir: std::path::PathBuf, workspace: std::path::PathBuf,
 expected_session_id: uuid::Uuid, http_success: bool, body: serde_json::Value,
}
fn main() -> Result<()> {
 let mut input = String::new();
 std::io::stdin().take(1 << 20).read_to_string(&mut input)?;
 let Case {id, session_dir, workspace, expected_session_id, http_success, body} =
     serde_json::from_str(&input)?;
 let selected=SavedProteusSelection { workspace, session_dir, session_id:expected_session_id };
 let req = serde_json::to_value(Request {id:&id, session_dir:&selected.session_dir,
      expected_session_id: expected_session_id})?;
 let accepted=http_success && checked_response(&body.to_string(),&id,&selected).is_ok();
 println!("{}",serde_json::json!({"request":req,"accepted":accepted}));
 Ok(())
}
'''
p=probe_root/'parser.rs';p.write_text(source)
compiled={}
wanted={'proteus_contracts','anyhow','serde','serde_json','uuid'}
log=W/'pr11e2e70-build/core-product-a0d6d5cd.jsonl'
for line in log.read_text().splitlines():
 x=json.loads(line)
 if x.get('reason')=='compiler-artifact' and x['target']['name'] in wanted:
  name=x['target']['name']
  files=[f for f in x['filenames'] if f.endswith('.rlib')]
  assert len(files)==1 and name not in compiled
  compiled[name]=Path(files[0]).resolve(strict=True)
assert compiled.keys()==wanted
root=compiled['proteus_contracts'].parent
assert all(p.parent==root for p in compiled.values())
tc=W/'toolchain/prefix'
env=dict(os.environ,PATH=f"{tc}/bin:{tc}/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld:{os.environ['PATH']}")
args=[x for k,pth in compiled.items() for x in ('--extern',f'{k}={pth}')]
subprocess.run([tc/'bin/rustc','--edition=2024','-Cstrip=symbols','-Cdebuginfo=0',
    '-L',f'dependency={root}',*args,p,'-o',probe_root/'parser'],env=env,check=True)
