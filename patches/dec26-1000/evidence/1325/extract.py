from pathlib import Path
from subprocess import check_output
base=Path('../../restored/desktop-render-current-e427')
def src(f):return check_output(['git','-C',str(base),'show','640c101:'+f],text=True)
def core(f):return Path('../../restored/cargo-home/git/checkouts/proteus-core-7355afd4bdf4a66a/d897559/crates/proteus-contracts/src/'+f).read_text()
def extract(s,start,end):return s[s.index(start):s.index(end,s.index(start))]
wire=core('app_protocol/transcript.rs')
out=extract(wire,'/// A page of one immutable display','/// Zero-based positions')
out+=extract(wire,'/// Older completed rows exist before','/// Direct, completed model calls')
out+=extract(wire,'#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]\npub struct AppTranscriptMessage','impl AppTranscriptMessage')
out+=extract(wire,'#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]\npub struct AppTranscriptTool','/// Latest accepted tool row in one source-validated display revision.')
out=out.replace('crate::domain::MessageId','uuid::Uuid').replace('crate::domain::ImageRef','serde_json::Value').replace('crate::domain::CallId','String').replace('crate::domain::SessionId','uuid::Uuid').replace('crate::contracts::ToolTerminalRef','serde_json::Value')
p=src('src/ui/chat/timeline/preview.rs')
out+=extract(p,'#[derive(Default, Clone)]','struct ResidentPreview')
out+=extract(p,'// History pages are addressed by their exclusive end.','// A disappeared hover')
out=out.replace('super::super::history::page_matches','page_matches').replace('proteus_contracts::app_protocol::AppTranscriptMessage','AppTranscriptMessage')
out+=extract(src('src/ui/chat/history.rs'),'pub(super) fn page_matches','/// A fractional target')
out=out.replace('pub(super)','pub')
fmt=src('src/ui/format.rs')
out+='mod format {\n'+extract(fmt,'pub fn peek_block','/// Leading part of a long tool result')+extract(fmt,'fn block_prefix_after(', '\nconst PREVIEW_LINES')+ '\n}\n'
cs=check_output(['git','-C','../../a-new-mobile-prefix/core-read','show','FETCH_HEAD:crates/proteus-core/src/app_server/http/sessions.rs'],text=True)
out+=extract(cs,'fn omit_large_archive_results','/// Read the prompt positions')
Path('src/extracted.rs').write_text(out)
